"""Print every data check and cleaning count quoted in METHODS.md, so anyone can reproduce them.

Run from the repo folder:  python check_data.py
"""
import numpy as np
import pandas as pd

import medistock as ms

CASE_FILES = ["health_performance.csv", "health_system.csv", "country.csv", "date.csv", "workforce.csv"]


def has_bom(path):
    """True if the file starts with the invisible UTF-8 'byte order mark' that Excel adds."""
    with open(path, "rb") as f:
        return f.read(3) == b"\xef\xbb\xbf"


def check_case_files():
    print("1. Case files (10Alytics, synthetic)")
    print(f"   {'file':<24}{'rows':>7}{'columns':>9}{'BOM':>6}{'missing cells':>15}{'duplicate rows':>16}")
    for name in CASE_FILES:
        path = ms.DATA_FOLDER + name
        table = pd.read_csv(path, encoding="utf-8-sig")      # utf-8-sig strips the BOM if there is one
        print(f"   {name:<24}{len(table):>7}{table.shape[1]:>9}{str(has_bom(path)):>6}"
              f"{int(table.isna().sum().sum()):>15}{int(table.duplicated().sum()):>16}")


def check_columns_we_use():
    print("\n2. Missing values in the columns MediStock uses")
    performance = pd.read_csv(ms.DATA_FOLDER + "health_performance.csv", encoding="utf-8-sig")
    used = ["system_id", "country_id", "date_id", "icu_occupancy_pct",
            "respiratory_illness_pct", "diabetes_prevalence_pct", "cardiovascular_prevalence_pct"]
    for column in used:
        print(f"   {column:<32} missing: {int(performance[column].isna().sum())}")
    keys = performance.duplicated(subset=["system_id", "date_id"]).sum()
    print(f"   duplicate (region, quarter) pairs: {int(keys)}")


def check_joins_and_filter():
    print("\n3. Joins and the African filter")
    read = lambda name: pd.read_csv(ms.DATA_FOLDER + name, encoding="utf-8-sig")
    performance = read("health_performance.csv")
    joined = (performance.merge(read("health_system.csv")[["system_id", "system_code"]], on="system_id")
              .merge(read("country.csv")[["country_id", "who_region"]], on="country_id")
              .merge(read("date.csv")[["date_id", "year_quarter"]], on="date_id"))
    regions = ms.load_african_regions()
    print(f"   rows before join: {len(performance)}  (212 regions x 28 quarters)")
    print(f"   rows after joining system, country and date tables: {len(joined)}")
    print(f"   rows after keeping WHO 'African Region' only: {len(regions)}")
    print(f"   countries: {regions['country_name'].nunique()} -> {sorted(regions['country_name'].unique())}")
    print(f"   regions: {regions['system_code'].nunique()}, quarters: {regions['date_id'].nunique()} "
          f"({regions['year_quarter'].iloc[0]} to {regions['year_quarter'].iloc[-1]})")
    per_region = regions.groupby("system_code")["date_id"].nunique()
    print(f"   every region has all quarters: {bool((per_region == per_region.max()).all())}")
    return regions


def check_demand(regions):
    print("\n4. Demand table")
    demand = ms.build_demand(regions)
    print(f"   rows: {len(demand)}  (28 regions x 28 quarters x 3 medicines)")
    print(f"   missing demand values: {int(demand['demand'].isna().sum())}, "
          f"zero or negative: {int((demand['demand'] <= 0).sum())}")
    summary = demand.groupby("medicine")["demand"].describe()[["min", "mean", "max"]].round(0)
    print(summary.to_string().replace("\n", "\n   "))


def check_external():
    print("\n5. External reference file (real, cited)")
    reference = ms.load_external_reference()
    print(f"   rows: {len(reference)}, missing cells: {int(reference.isna().sum().sum())}, "
          f"rows without an https source: {int((~reference['source_url'].str.startswith('https://')).sum())}")
    kind = reference["item"].str.split(": ").str[0]
    print("   rows by kind of figure:", kind.value_counts().to_dict())
    facts = ms.medicine_facts(reference)
    for medicine, values in facts.items():
        print(f"   {medicine:<20} ${values['price_per_pack']:.2f} per pack of 100, "
              f"shelf life {values['shelf_life_months']:.0f} months = {values['shelf_life_months'] // 3:.0f} quarters")


def worked_regression_example(region="NGA-R02", medicine="Metformin 500mg", last_index=20):
    """The linear model's weights when trained up to one quarter, and its forecast for the next one."""
    print(f"\n6. Worked regression example: {medicine}, {region}")
    demand = ms.build_demand(ms.load_african_regions())
    by_medicine = demand[demand["medicine"] == medicine].sort_values("date_id")
    series = [(g["demand"].to_numpy(), g["icu"].to_numpy()) for _, g in by_medicine.groupby("region")]
    weights = ms.train_linear_model(series, last_index)
    one = by_medicine[by_medicine["region"] == region]
    d, icu, q = one["demand"].to_numpy(), one["icu"].to_numpy(), one["quarter"].to_numpy()
    x = ms.growth_features(d, icu, last_index)
    growth = weights @ x
    print(f"   trained on quarters up to {q[last_index]} ({len(series)} regions, {len(series) * (last_index - 1)} examples)")
    sign = lambda w: f"- {abs(w):.4f}" if w < 0 else f"+ {w:.4f}"
    print(f"   next growth = {weights[0]:.4f} {sign(weights[1])} x last growth {sign(weights[2])} x ICU change")
    print(f"   inputs at {q[last_index]}: last growth = {x[1]:.4f}, ICU change = {x[2]:.4f}")
    print(f"   predicted growth = {growth:.4f}, so forecast = {d[last_index]:,.0f} x (1 + {growth:.4f}) "
          f"= {d[last_index] * (1 + growth):,.0f} packs")
    print(f"   Holt forecast = {ms.holt_forecast(d[:last_index + 1]):,.0f}, naive = {d[last_index]:,.0f}, "
          f"actual {q[last_index + 1]} = {d[last_index + 1]:,.0f}")


if __name__ == "__main__":
    check_case_files()
    check_columns_we_use()
    check_demand(check_joins_and_filter())
    check_external()
    worked_regression_example()
