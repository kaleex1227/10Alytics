"""Tests for medistock.py. Run from the repo folder with:  python -m pytest -q

Unit tests check each rule on small hand-made numbers.
Integration tests run a full quarter on the case data and check the rules always hold.
"""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))    # so data/ is found
import medistock as ms


# ---------- unit tests: each rule on its own ----------

def test_holt_forecast_follows_a_steady_trend():
    history = [100, 110, 120, 130, 140]
    assert ms.holt_forecast(history) == pytest.approx(150, abs=1)


def test_holt_forecast_never_negative():
    assert ms.holt_forecast([50, 30, 10, 1, 0]) >= 0


def test_surge_flag_needs_15_percent_rise():
    assert ms.is_surge([100, 100, 100, 100, 115])
    assert not ms.is_surge([100, 100, 100, 100, 114])


def test_surge_flag_needs_five_quarters():
    assert not ms.is_surge([100, 200])


def test_fefo_uses_the_soonest_batch_first():
    batches = pd.DataFrame({"qty": [100, 100], "expires_in": [3, 1]})
    expired, usable = ms.use_stock_fefo(batches, demand_per_quarter=100)
    assert expired == []          # the batch expiring in quarter 1 is used first, so nothing is wasted
    assert usable == 200


def test_fefo_reports_stock_that_expires_unused():
    batches = pd.DataFrame({"qty": [500], "expires_in": [2]})
    expired, usable = ms.use_stock_fefo(batches, demand_per_quarter=100)
    assert expired == [(300, 2)]  # 200 used over 2 quarters, 300 left on the expiry date
    assert usable == 200


# ---------- integration tests: a full quarter on the case data ----------

@pytest.fixture(scope="module")
def demand():
    return ms.build_demand(ms.load_african_regions())


@pytest.fixture(scope="module", params=["2020 Q2", "2020 Q4", "2024 Q4"])
def quarter_result(request, demand):
    return ms.run_quarter(demand, request.param)


def test_data_covers_28_african_regions_and_28_quarters(demand):
    assert demand["region"].nunique() == 28
    assert demand["date_id"].nunique() == 28


def test_forecast_uses_no_future_data(demand):
    early = ms.make_plans(demand, as_of_id=10)
    changed = demand.copy()
    changed.loc[changed["date_id"] > 10, "demand"] *= 100      # wreck the future
    assert early.equals(ms.make_plans(changed, as_of_id=10))


def test_transfers_stay_inside_one_country(quarter_result):
    position, actions, _ = quarter_result
    country = dict(zip(position["region"], position["country"]))
    transfers = actions[actions["from"] != "Medical store"]
    for move in transfers.to_dict("records"):
        assert country[move["from"]] == country[move["to"]]


def test_no_region_sends_to_itself(quarter_result):
    _, actions, _ = quarter_result
    assert (actions["from"] != actions["to"]).all()


def test_every_action_meets_the_minimum_size(quarter_result):
    _, actions, _ = quarter_result
    assert (actions["qty"] >= ms.MIN_MOVE_PACKS - 1).all()     # -1 allows for rounding


def test_expiry_rescues_never_move_more_than_would_expire(quarter_result):
    position, actions, _ = quarter_result
    rescues = actions[actions["type"] == "Expiry rescue"]
    for (donor, medicine), moved in rescues.groupby(["from", "medicine"]):
        row = position[(position["region"] == donor) & (position["medicine"] == medicine)].iloc[0]
        assert moved["qty"].sum() <= row["expiring"] + 1


def test_donors_keep_their_own_safety_stock(demand):
    """A calm region only gives away stock above lead time plus safety stock."""
    as_of_id = demand.loc[demand["quarter"] == "2020 Q4", "date_id"].iloc[0]
    plans = ms.make_plans(demand, as_of_id)
    position = ms.stock_position(plans, ms.simulate_stock(plans))
    spare_before = position.set_index(["region", "medicine"])["spare"].copy()
    moves = ms.surge_prepositions(position)
    for move in moves:
        assert move["qty"] <= spare_before[(move["from"], move["medicine"])] + 1


def test_surge_prepositions_only_go_to_surging_regions(quarter_result):
    position, actions, _ = quarter_result
    surging = set(position.loc[position["surge"], "region"] + "|" + position.loc[position["surge"], "medicine"])
    for move in actions[actions["type"] == "Surge pre-position"].to_dict("records"):
        assert f"{move['to']}|{move['medicine']}" in surging


def test_backtest_matches_the_documented_numbers(demand):
    stats = ms.backtest(demand)
    assert stats["surge_flags"] == 53
    assert stats["lasted_pct"] == 91
    assert stats["hint_precision_pct"] == 5


def test_forecast_comparison_matches_the_documented_numbers(demand):
    errors = ms.compare_forecasts(demand)
    assert errors == {"Naive (same as last quarter)": 4.51, "Holt's smoothing": 4.35, "Linear regression": 4.38}


def test_linear_model_only_learns_from_the_past(demand):
    amox = demand[demand["medicine"] == "Amoxicillin 250mg"].sort_values("date_id")
    series = [(g["demand"].to_numpy(), g["icu"].to_numpy()) for _, g in amox.groupby("region")]
    before = ms.train_linear_model(series, 10)
    wrecked = [(d.copy(), icu) for d, icu in series]
    for d, _ in wrecked:
        d[12:] *= 50                      # change the future only
    assert (ms.train_linear_model(wrecked, 10) == before).all()


# --- External reference data (real, cited) ---

def test_prices_come_from_the_cited_table():
    facts = ms.medicine_facts(ms.load_external_reference())
    assert facts["Amoxicillin 250mg"]["price_per_pack"] == 4.67
    assert facts["Metformin 500mg"]["price_per_pack"] == 1.66
    assert facts["Amlodipine 5mg"]["price_per_pack"] == 1.91
    demand = ms.build_demand(ms.load_african_regions())
    prices = demand.groupby("medicine")["price"].unique()
    assert all(len(p) == 1 for p in prices)        # one price per medicine, everywhere


def test_every_reference_row_has_a_source_link():
    reference = ms.load_external_reference()
    assert reference["source_url"].str.startswith("https://").all()
    assert reference[["item", "country", "value", "unit", "year", "source_name"]].notna().all().all()


def test_simulated_expiry_never_passes_shelf_life():
    demand = ms.build_demand(ms.load_african_regions())
    demand["shelf_life_quarters"] = 3                # pretend the medicine only lasts 9 months
    plans = ms.make_plans(demand, as_of_id=12)
    assert ms.simulate_stock(plans)["expires_in"].max() <= 3


def test_only_value_based_waste_rates_are_benchmarks():
    benchmarks = ms.waste_benchmarks(ms.load_external_reference())
    assert set(benchmarks) == {"Ethiopia"}           # South Africa's 15.2% counts items, so it is left out
    assert sorted(b["value"] for b in benchmarks["Ethiopia"]) == [3.68, 4.87, 5.0, 6.3]
