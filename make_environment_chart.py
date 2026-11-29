"""Draws charts/10_environment_estimate.png: active ingredient (kg) that would expire unused in 2020 Q4,
and how much of it the suggested expiry rescues keep in use. Active ingredient = packs x 100 x strength (mg).
Stock is simulated, so this is an estimate, not a measurement."""
import re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import medistock as m

INK, ACC, ACC2, MUTE, BG = "#493A35", "#C2551F", "#2F6F73", "#B4A79F", "#FFF9F4"


def active_ingredient_kg(medicine, packs):
    strength_mg = int(re.search(r"(\d+)mg", medicine).group(1))
    return packs * 100 * strength_mg / 1e6


def main(as_of="2020 Q4"):
    demand = m.build_demand(m.load_african_regions())
    position, actions, _ = m.run_quarter(demand, as_of)
    rescues = actions[actions["type"] == "Expiry rescue"]
    names, expiring, kept = [], [], []
    for medicine in sorted(position["medicine"].unique()):
        names.append(medicine)
        expiring.append(active_ingredient_kg(medicine, position.loc[position["medicine"] == medicine, "expiring"].sum()))
        kept.append(active_ingredient_kg(medicine, rescues.loc[rescues["medicine"] == medicine, "qty"].sum()))

    plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": BG, "axes.edgecolor": MUTE,
                         "xtick.color": INK, "ytick.color": INK, "font.size": 10})
    fig, ax = plt.subplots(figsize=(8, 3.8))
    y = range(len(names))
    ax.barh([i + 0.2 for i in y], expiring, height=0.38, color=MUTE, label="Would expire unused")
    ax.barh([i - 0.2 for i in y], kept, height=0.38, color=ACC2, label="Kept in use by expiry rescues")
    for i, (e, k) in enumerate(zip(expiring, kept)):
        ax.text(e + 25, i + 0.2, f"{e:,.0f} kg", va="center", color=INK, fontsize=9)
        ax.text(k + 25, i - 0.2, f"{k:,.0f} kg", va="center", color=INK, fontsize=9)
    ax.set_yticks(list(y))
    ax.set_yticklabels(names)
    ax.invert_yaxis()
    ax.set_xlabel("Active ingredient, kg (estimate from simulated stock)", color=INK)
    ax.set_xlim(0, max(expiring) * 1.18)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color=MUTE, alpha=0.3, lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.2, ncol=2, labelcolor=INK)
    ax.set_title(f"{as_of}: {sum(kept):,.0f} kg of {sum(expiring):,.0f} kg kept out of disposal",
                 color=INK, loc="left", fontsize=11, pad=26)
    fig.tight_layout()
    fig.savefig("charts/10_environment_estimate.png", dpi=160)
    print([round(v, 1) for v in expiring], [round(v, 1) for v in kept])


if __name__ == "__main__":
    main()
