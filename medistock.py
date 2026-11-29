"""
MediStock Africa: medicine demand early warning and stock rebalancing.

What this script does, step by step:
  1. Load the case data for the 28 African regions (one row per region per quarter).
  2. Turn health signals into quarterly demand for 3 medicines:
       respiratory illness    -> amoxicillin
       diabetes               -> metformin
       cardiovascular disease -> amlodipine
  3. Forecast next quarter's demand with Holt's smoothing (a level plus a trend).
  4. Flag a "surge" when demand is 15% or more above its average over the previous 4 quarters.
  5. Create SIMULATED stock (the case data has no stock data), as batches with expiry dates.
  6. Recommend actions, cheapest first:
       a. Expiry rescue:        stock that will expire unused goes to a region that needs it
       b. Surge pre-position:   a region in a surge gets spare stock from a calm region
       c. Order:                whatever is still missing is ordered from the medical store
  7. Backtest the surge rule on 2019-2024 to see how reliable it is.
  8. Compare three forecasting models (naive, Holt, linear regression) on the same history.

Transfers only happen inside one country. MediStock only recommends: a pharmacist approves,
and the national or regional medical store delivers on its normal routes.

How to run:
    python medistock.py                 decisions as of 2020 Q4 (mid-surge)
    python medistock.py "2024 Q4"       decisions as of any other quarter
    python medistock.py --export        also writes app_data.json for the web app

Needs: Python 3.10+, pandas, numpy. The CSV files go in the data/ folder.
The case data is synthetic and the stock is simulated, so none of this is real-world evidence.
Prices and shelf life are real, cited figures read from data/external/external_reference.csv,
and so are the published waste benchmarks we compare the simulated waste with.
"""
import json
import sys

import numpy as np
import pandas as pd

DATA_FOLDER = "data/"

# Rules (change these to test other settings)
SURGE_RATIO = 1.15        # surge = demand at least 15% above the average of the previous 4 quarters
LEAD_QUARTERS = 1         # an order or a transfer takes about one quarter to arrive
SAFETY_QUARTERS = 1       # every region keeps one extra quarter of demand as safety stock
HORIZON_QUARTERS = 4      # how far ahead we check for expiring stock
MIN_QUARTERS_LEFT = 2     # only move a batch if it has at least 2 quarters before it expires
MIN_MOVE_PACKS = 100      # smaller moves are not worth the trip

# Medicine: (signal column, packs of 100 used per affected person per quarter).
# The usage rates are assumptions made for this demo.
MEDICINES = {
    "Amoxicillin 250mg": ("respiratory_illness_pct", 0.0135),
    "Metformin 500mg": ("diabetes_prevalence_pct", 0.036),
    "Amlodipine 5mg": ("cardiovascular_prevalence_pct", 0.027),
}

EXTERNAL_FILE = "external/external_reference.csv"   # inside DATA_FOLDER


def load_external_reference():
    """Read the cited reference table (prices, shelf life, published benchmarks)."""
    return pd.read_csv(DATA_FOLDER + EXTERNAL_FILE)


def medicine_facts(reference):
    """Price per pack of 100 (USD) and shelf life (months) for each medicine, from the cited table.
    Rows look like item = "price_per_pack: Metformin 500mg"."""
    facts = {}
    for row in reference.itertuples():
        if ": " not in row.item:
            continue
        kind, medicine = row.item.split(": ")
        facts.setdefault(medicine, {})[kind] = float(row.value)
    return facts


def waste_benchmarks(reference):
    """Published waste rates (% of medicine value), one list per country. Other kinds of figure
    (share of items, money totals, availability) are kept as context only, because their units differ."""
    rates = reference[reference["item"] == "waste_rate_pct"]
    benchmarks = {}
    for row in rates.itertuples():
        benchmarks.setdefault(row.country, []).append(
            {"value": float(row.value), "year": int(row.year), "source": row.source_name, "url": row.source_url})
    return benchmarks


# ---------------------------------------------------------------------------
# Step 1 and 2: data and demand
# ---------------------------------------------------------------------------

def load_african_regions():
    """Join the case tables and keep the African regions, sorted by region and quarter."""
    performance = pd.read_csv(DATA_FOLDER + "health_performance.csv", encoding="utf-8-sig")
    systems = pd.read_csv(DATA_FOLDER + "health_system.csv", encoding="utf-8-sig")
    countries = pd.read_csv(DATA_FOLDER + "country.csv", encoding="utf-8-sig")
    dates = pd.read_csv(DATA_FOLDER + "date.csv", encoding="utf-8-sig")

    df = performance.merge(systems[["system_id", "system_code", "population_thousands"]], on="system_id")
    df = df.merge(countries[["country_id", "country_name", "who_region"]], on="country_id")
    df = df.merge(dates[["date_id", "year_quarter"]], on="date_id")
    df = df[df["who_region"] == "African Region"]
    return df.sort_values(["system_code", "date_id"])


def build_demand(regions):
    """Quarterly demand in packs, per region and medicine = affected people x usage rate."""
    facts = medicine_facts(load_external_reference())
    tables = []
    for medicine, (signal, rate) in MEDICINES.items():
        people = regions["population_thousands"] * 1000 * regions[signal] / 100
        if signal == "diabetes_prevalence_pct":
            people = people * 0.55    # diabetes is measured in adults aged 20-79, about 55% of people
        tables.append(pd.DataFrame({
            "region": regions["system_code"],
            "country": regions["country_name"],
            "date_id": regions["date_id"],
            "quarter": regions["year_quarter"],
            "medicine": medicine,
            "demand": people * rate,
            "price": facts[medicine]["price_per_pack"],             # cited price, see data/external
            "shelf_life_quarters": facts[medicine]["shelf_life_months"] // 3,
            "icu": regions["icu_occupancy_pct"],     # used by the linear model in step 8
        }))
    return pd.concat(tables, ignore_index=True)


# ---------------------------------------------------------------------------
# Step 3 and 4: forecast and surge flag
# ---------------------------------------------------------------------------

def holt_forecast(history, alpha=0.5, beta=0.2):
    """Holt's linear smoothing: track a level and a trend, return next quarter's forecast."""
    level = history[0]
    trend = history[1] - history[0]
    for value in history[1:]:
        previous_level = level
        level = alpha * value + (1 - alpha) * (level + trend)
        trend = beta * (level - previous_level) + (1 - beta) * trend
    return max(0.0, level + trend)


def is_surge(history):
    """True if the latest quarter is SURGE_RATIO above the average of the 4 quarters before it."""
    if len(history) < 5:
        return False
    recent_average = np.mean(history[-5:-1])
    return history[-1] >= SURGE_RATIO * recent_average


def make_plans(demand, as_of_id):
    """For each region and medicine, using only data up to the as-of quarter:
    forecast, surge flag, and the demand we plan for next quarter."""
    plans = []
    known = demand[demand["date_id"] <= as_of_id]
    for (region, medicine), group in known.groupby(["region", "medicine"]):
        history = group["demand"].to_numpy()
        forecast = holt_forecast(history)
        surge = is_surge(history)
        rise = history[-1] / np.mean(history[-5:-1]) - 1 if len(history) >= 5 else 0.0
        # In a surge, assume demand stays at least at today's level for another quarter.
        plan = max(forecast, history[-1]) if surge else forecast
        plans.append({
            "region": region, "country": group["country"].iloc[0], "medicine": medicine,
            "price": group["price"].iloc[0],
            "shelf_life_quarters": group["shelf_life_quarters"].iloc[0], "latest": history[-1], "forecast": forecast,
            "plan": plan, "surge": surge, "rise": rise,
        })
    return pd.DataFrame(plans)


# ---------------------------------------------------------------------------
# Step 5: simulated stock
# ---------------------------------------------------------------------------

def simulate_stock(plans, seed=7):
    """SIMULATED stock: 2 or 3 batches per region and medicine, each with an expiry date.
    Some regions hold far too much and some too little, which is the problem MediStock fixes.
    The same seed gives every region the same stocking pattern in every quarter."""
    rng = np.random.default_rng(seed)
    batches = []
    for plan in plans.itertuples():
        quarters_of_stock = rng.choice([0.5, 0.8, 1.0, 1.5, 2.6]) * rng.uniform(0.8, 2.2)
        number_of_batches = rng.integers(2, 4)
        shares = rng.dirichlet(np.ones(number_of_batches))
        for share in shares:
            batches.append({
                "region": plan.region,
                "medicine": plan.medicine,
                "qty": round(share * quarters_of_stock * plan.plan),
                # 1 to 8 quarters from now (up to 2 years), never past the cited shelf life
                "expires_in": min(int(rng.integers(1, 9)), int(plan.shelf_life_quarters)),
            })
    return pd.DataFrame(batches)


def use_stock_fefo(batches, demand_per_quarter):
    """Use stock first-expiry-first-out for HORIZON_QUARTERS.
    Returns a list of (units, quarters left) for stock that expires unused, and the usable units."""
    stock = [[row.qty, row.expires_in] for row in batches.sort_values("expires_in").itertuples()]
    expired = []
    for quarter in range(1, HORIZON_QUARTERS + 1):
        still_needed = demand_per_quarter
        for batch in stock:
            units, expires_in = batch
            if expires_in >= quarter and units > 0 and still_needed > 0:
                used = min(units, still_needed)
                batch[0] -= used
                still_needed -= used
        for batch in stock:
            units, expires_in = batch
            if expires_in == quarter and units > 0:
                expired.append((units, quarter))
                batch[0] = 0
    expired_units = sum(units for units, _ in expired)
    usable_units = batches["qty"].sum() - expired_units
    return expired, usable_units


def stock_position(plans, batches):
    """Per region and medicine: stock on hand, stock that will expire, the gap and the spare."""
    rows = []
    for plan in plans.itertuples(index=False):
        own = batches[(batches["region"] == plan.region) & (batches["medicine"] == plan.medicine)]
        expiring, usable = use_stock_fefo(own, plan.plan)
        target = plan.plan * (LEAD_QUARTERS + SAFETY_QUARTERS)    # what the region should hold
        row = plan._asdict()
        row.update({
            "on_hand": own["qty"].sum(),
            "expiring_batches": expiring,
            "expiring": sum(units for units, _ in expiring),
            "gap": max(0.0, target - usable),       # how much it is short
            "spare": max(0.0, usable - target),     # how much it could give away
            "batches": own[["qty", "expires_in"]].values.tolist(),
        })
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Step 6: recommendations
# ---------------------------------------------------------------------------

def expiry_rescues(position):
    """Send stock that would expire unused to regions in the same country that are short."""
    moves = []
    for donor in position.itertuples():
        for units, quarters_left in donor.expiring_batches:
            if quarters_left < MIN_QUARTERS_LEFT:
                continue    # too close to expiry for the receiver to use it in time
            short = position[(position["country"] == donor.country) & (position["medicine"] == donor.medicine)
                             & (position["region"] != donor.region) & (position["gap"] > 0)]
            for i in short.sort_values("gap", ascending=False).index:
                qty = min(units, position.at[i, "gap"])
                if qty < MIN_MOVE_PACKS:
                    continue
                moves.append({"type": "Expiry rescue", "medicine": donor.medicine, "from": donor.region,
                              "to": position.at[i, "region"], "qty": qty, "value_usd": qty * donor.price,
                              "reason": f"would expire unused at {donor.region} in {quarters_left} quarters"})
                position.at[i, "gap"] -= qty
                units -= qty
    return moves


def surge_prepositions(position):
    """Top up regions in a surge with spare stock from calm regions in the same country."""
    moves = []
    for receiver in position[position["surge"] & (position["gap"] > 0)].itertuples():
        donors = position[(position["country"] == receiver.country) & (position["medicine"] == receiver.medicine)
                          & (~position["surge"]) & (position["spare"] > 0)]
        gap = position.at[receiver.Index, "gap"]
        for i in donors.sort_values("spare", ascending=False).index:
            qty = min(gap, position.at[i, "spare"])
            if qty < MIN_MOVE_PACKS:
                continue
            moves.append({"type": "Surge pre-position", "medicine": receiver.medicine,
                          "from": position.at[i, "region"], "to": receiver.region, "qty": qty,
                          "value_usd": qty * receiver.price,
                          "reason": f"demand at {receiver.region} up {receiver.rise:.0%} on its 4-quarter average"})
            position.at[i, "spare"] -= qty
            gap -= qty
        position.at[receiver.Index, "gap"] = gap
    return moves


def orders(position):
    """Whatever is still short becomes an order to the medical store (urgent if in a surge)."""
    moves = []
    for row in position[position["gap"] >= MIN_MOVE_PACKS].itertuples():
        if row.surge:
            kind, reason = "Urgent order", "surge, and nearby regions could not cover it"
        else:
            kind, reason = "Routine order", "stock below lead time plus safety stock"
        moves.append({"type": kind, "medicine": row.medicine, "from": "Medical store", "to": row.region,
                      "qty": row.gap, "value_usd": row.gap * row.price, "reason": reason})
    return moves


def run_quarter(demand, as_of):
    """Run the whole pipeline for one quarter. Returns the stock position and the recommendations."""
    as_of_id = demand.loc[demand["quarter"] == as_of, "date_id"].iloc[0]
    plans = make_plans(demand, as_of_id)
    position = stock_position(plans, simulate_stock(plans))
    expiring_value = (position["expiring"] * position["price"]).sum()    # before any transfers
    moves = expiry_rescues(position) + surge_prepositions(position) + orders(position)
    actions = pd.DataFrame(moves, columns=["type", "medicine", "from", "to", "qty", "value_usd", "reason"])
    actions["qty"] = actions["qty"].round().astype(int)
    actions["value_usd"] = actions["value_usd"].round().astype(int)
    return position, actions, expiring_value


# ---------------------------------------------------------------------------
# Step 7: backtest
# ---------------------------------------------------------------------------

def backtest(demand):
    """Replay 2019-2024. Two questions:
    - After a surge flag, is the next quarter still high? (pre-positioning only pays off if yes)
    - Does a smaller rise (5%+) warn of a surge a quarter early? (true early warning)"""
    flags = lasted = hints = hints_correct = 0
    for _, group in demand.groupby(["region", "medicine"]):
        history = group["demand"].to_numpy()
        for t in range(5, len(history) - 1):
            surge_now = is_surge(history[:t + 1])
            surge_next = is_surge(history[:t + 2])
            if surge_now:
                flags += 1
                before_surge = np.mean(history[t - 4:t])
                if history[t + 1] >= 1.05 * before_surge:
                    lasted += 1
            small_rise = (not surge_now) and history[t] >= 1.05 * np.mean(history[t - 4:t])
            if small_rise:
                hints += 1
                if surge_next:
                    hints_correct += 1
    return {"surge_flags": flags, "lasted_pct": round(100 * lasted / max(flags, 1)),
            "hints": hints, "hints_correct": hints_correct,
            "hint_precision_pct": round(100 * hints_correct / max(hints, 1))}


# ---------------------------------------------------------------------------
# Step 8: which forecasting model works best?
# ---------------------------------------------------------------------------

def naive_forecast(history):
    """The simplest possible forecast: next quarter will be the same as this quarter."""
    return history[-1]


def growth_features(demand, icu, i):
    """Inputs for the linear model at quarter i: a constant, last quarter's growth in demand,
    and the change in ICU occupancy (as a fraction). Only uses data up to quarter i."""
    return [1.0, demand[i] / demand[i - 1] - 1, (icu[i] - icu[i - 1]) / 100]


def train_linear_model(series, last_index):
    """Fit a linear regression (least squares) that predicts next quarter's growth in demand.
    It only learns from quarters up to last_index, so it never sees the future."""
    inputs, targets = [], []
    for demand, icu in series:
        for i in range(1, last_index):
            inputs.append(growth_features(demand, icu, i))
            targets.append(demand[i + 1] / demand[i] - 1)
    weights, *_ = np.linalg.lstsq(np.array(inputs), np.array(targets), rcond=None)
    return weights


def compare_forecasts(demand, first_index=8):
    """Rolling test: for every quarter from first_index on, forecast the NEXT quarter with each model
    using only data known at the time, and record the error. Returns mean absolute % error per model."""
    errors = {"Naive (same as last quarter)": [], "Holt's smoothing": [], "Linear regression": []}
    for _, by_medicine in demand.groupby("medicine"):
        series = [(g["demand"].to_numpy(), g["icu"].to_numpy())
                  for _, g in by_medicine.sort_values("date_id").groupby("region")]
        for i in range(first_index, len(series[0][0]) - 1):
            weights = train_linear_model(series, i)
            for demand_series, icu in series:
                actual = demand_series[i + 1]
                forecasts = {
                    "Naive (same as last quarter)": naive_forecast(demand_series[:i + 1]),
                    "Holt's smoothing": holt_forecast(demand_series[:i + 1]),
                    "Linear regression": demand_series[i] * (1 + weights @ growth_features(demand_series, icu, i)),
                }
                for model, forecast in forecasts.items():
                    errors[model].append(abs(forecast - actual) / actual * 100)
    return {model: round(float(np.mean(values)), 2) for model, values in errors.items()}


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def print_report(as_of, position, actions, expiring_value, stats):
    print(f"\nMediStock decisions as of {as_of}  (synthetic case data, SIMULATED stock)")
    print(f"Regions in a surge: {position.loc[position['surge'], 'region'].nunique()} of "
          f"{position['region'].nunique()}  |  stock value that would expire unused: ${expiring_value:,.0f}\n")
    if actions.empty:
        print("No actions needed.")
    else:
        for kind in ["Expiry rescue", "Surge pre-position", "Urgent order", "Routine order"]:
            subset = actions[actions["type"] == kind].sort_values("value_usd", ascending=False)
            if len(subset) > 0:
                print(f"{kind}: {len(subset)} requests, ${subset['value_usd'].sum():,}. Top 3:")
                print(subset.head(3).drop(columns="type").to_string(index=False), "\n")
    print("Every request needs a pharmacist's approval. The medical store then schedules delivery.\n")
    print(f"Backtest 2019-2024: {stats['surge_flags']} surge flags, next quarter still high "
          f"{stats['lasted_pct']}% of the time. Small rises warned of a surge only "
          f"{stats['hint_precision_pct']}% of the time ({stats['hints_correct']} of {stats['hints']}), "
          "so they are shown as 'watch', never as orders.")
    print("\nForecast error, next quarter, 2020-2024 (mean absolute % error, lower is better):")
    for model, error in stats["forecast_error"].items():
        print(f"  {model:30s} {error:.2f}%")


def export_for_app(demand, path="app_data.json"):
    """Write every quarter's results to one JSON file, so the web app shows exactly these numbers."""
    quarters = demand.drop_duplicates("date_id").sort_values("date_id")
    histories = {}
    for (region, medicine), group in demand.groupby(["region", "medicine"]):
        histories[f"{region}|{medicine}"] = [round(v) for v in group["demand"]]
    output = {"quarters": [], "results": {}, "history": histories,
              "quarter_labels": quarters["quarter"].tolist(),
              "backtest": {**backtest(demand), "forecast_error": compare_forecasts(demand)},
              "rules": {"surge_ratio": SURGE_RATIO, "lead_quarters": LEAD_QUARTERS,
                        "safety_quarters": SAFETY_QUARTERS, "min_quarters_left": MIN_QUARTERS_LEFT,
                        "min_move_packs": MIN_MOVE_PACKS}}
    expiring_by_country, held_by_country = {}, {}
    for quarter in quarters["quarter"].iloc[4:]:            # need 5 quarters of history to start
        position, actions, expiring_value = run_quarter(demand, quarter)
        for country, group in position.groupby("country"):
            expiring_by_country[country] = expiring_by_country.get(country, 0) + (group["expiring"] * group["price"]).sum()
            held_by_country[country] = held_by_country.get(country, 0) + (group["on_hand"] * group["price"]).sum()
        output["quarters"].append(quarter)
        output["results"][quarter] = {
            "expiring_value": round(expiring_value),
            "stock_value": round((position["on_hand"] * position["price"]).sum()),
            "rows": [{"region": r.region, "country": r.country, "medicine": r.medicine, "price": r.price,
                      "forecast": round(r.forecast), "plan": round(r.plan), "surge": bool(r.surge),
                      "rise": round(r.rise, 3), "on_hand": int(r.on_hand), "expiring": round(r.expiring),
                      "batches": [[int(q), int(e)] for q, e in r.batches]}
                     for r in position.itertuples()],
            "actions": actions.to_dict("records"),
        }
    output["benchmarks"] = benchmark_table(expiring_by_country, held_by_country)
    output["medicine_facts"] = medicine_facts(load_external_reference())
    with open(path, "w") as f:
        json.dump(output, f, separators=(",", ":"))
    print(f"Wrote {path} ({len(output['quarters'])} quarters).")


def benchmark_table(expiring_by_country, held_by_country):
    """SIMULATED waste per country (value expiring / value held, summed over all quarters)
    next to the REAL published waste rates for that country, where one exists."""
    real = waste_benchmarks(load_external_reference())
    table = []
    for country in sorted(held_by_country):
        simulated = 100 * expiring_by_country[country] / held_by_country[country]
        table.append({"country": country, "simulated_pct": round(simulated, 2), "published": real.get(country, [])})
    return table


def main():
    args = [a for a in sys.argv[1:] if a != "--export"]
    as_of = args[0] if args else "2020 Q4"
    demand = build_demand(load_african_regions())
    position, actions, expiring_value = run_quarter(demand, as_of)
    stats = backtest(demand)
    stats["forecast_error"] = compare_forecasts(demand)
    print_report(as_of, position, actions, expiring_value, stats)
    if "--export" in sys.argv:
        export_for_app(demand)


if __name__ == "__main__":
    main()
