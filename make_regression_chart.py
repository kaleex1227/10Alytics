"""Draw charts/09_regression_example.png, the chart used in METHODS.md section 4.

Left: the regression line. Each dot is one region-quarter (metformin, up to 2023 Q1).
Right: one region over time, with the rolling one-step forecasts from the regression and Holt.

Run from the repo folder:  python make_regression_chart.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import medistock as ms

INK, ACC, ACC2, MUTE, BG = "#493A35", "#C2551F", "#2F6F73", "#B4A79F", "#FFF9F4"
REGION, MEDICINE, TRAIN_UP_TO = "NGA-R02", "Metformin 500mg", 20     # index 20 = 2023 Q1

demand = ms.build_demand(ms.load_african_regions())
by_medicine = demand[demand["medicine"] == MEDICINE].sort_values("date_id")
series = [(g["demand"].to_numpy(), g["icu"].to_numpy()) for _, g in by_medicine.groupby("region")]
one = by_medicine[by_medicine["region"] == REGION]
d, icu, quarters = one["demand"].to_numpy(), one["icu"].to_numpy(), one["quarter"].to_numpy()

# Left panel: the training examples and the fitted line (ICU change held at zero)
weights = ms.train_linear_model(series, TRAIN_UP_TO)
last_growth, next_growth = [], []
for dem, _ in series:
    for i in range(1, TRAIN_UP_TO):
        last_growth.append(100 * (dem[i] / dem[i - 1] - 1))
        next_growth.append(100 * (dem[i + 1] / dem[i] - 1))
x_line = np.linspace(min(last_growth), max(last_growth), 50)
y_line = 100 * (weights[0] + weights[1] * x_line / 100)

# Right panel: rolling one-step forecasts, each one using only data known at the time
steps = range(8, len(d) - 1)
regression = [d[i] * (1 + ms.train_linear_model(series, i) @ ms.growth_features(d, icu, i)) for i in steps]
holt = [ms.holt_forecast(d[:i + 1]) for i in steps]
x_forecast = [i + 1 for i in steps]                      # each forecast is for the following quarter

plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": BG, "axes.edgecolor": MUTE,
                     "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                     "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False})
fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.4), gridspec_kw={"width_ratios": [1, 1.35]})

left.scatter(last_growth, next_growth, s=10, color=MUTE, alpha=0.55, lw=0)
left.plot(x_line, y_line, color=ACC, lw=2)
left.axhline(0, color=MUTE, lw=0.6)
left.axvline(0, color=MUTE, lw=0.6)
left.set_xlabel("Growth last quarter (%)")
left.set_ylabel("Growth next quarter (%)")
left.set_title(f"The regression line ({len(last_growth)} region-quarters, to 2023 Q1)", color=INK, fontsize=10.5)
left.text(0.97, 0.95, f"next = {100 * weights[0]:.2f}% {'-' if weights[1] < 0 else '+'} {abs(weights[1]):.2f} x last\n(ICU change held at 0)",
          transform=left.transAxes, ha="right", va="top", fontsize=9, color=INK)

positions = np.arange(len(d))
right.plot(positions, d / 1000, color=INK, lw=2, label="Actual demand")
right.plot(x_forecast, np.array(regression) / 1000, color=ACC, lw=1.6, ls="--", label="Linear regression forecast")
right.plot(x_forecast, np.array(holt) / 1000, color=ACC2, lw=1.6, ls=":", label="Holt forecast")
right.set_xticks(positions[::4], quarters[::4])
right.set_ylabel("Packs of 100 (thousands)")
right.set_title(f"{MEDICINE}, {REGION}: one-step forecasts vs actual", color=INK, fontsize=10.5)
right.legend(frameon=False, fontsize=8.5, loc="upper left")
right.grid(axis="y", color=MUTE, alpha=0.3, lw=0.6)

fig.text(0.01, -0.03, "Synthetic case data (10Alytics 2026). Demand = people affected x an assumed usage rate. "
         "Each forecast uses only data known at the time.", fontsize=7.5, color="#8A7B73")
fig.tight_layout()
fig.savefig("charts/09_regression_example.png", dpi=160, bbox_inches="tight")
print("Saved charts/09_regression_example.png")
