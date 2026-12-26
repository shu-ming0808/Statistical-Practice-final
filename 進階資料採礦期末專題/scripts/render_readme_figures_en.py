"""Build the README figures from the published daily aggregates, without model fitting."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DAILY = ROOT / "results/daily"
IMAGES = ROOT / "docs/images"
INK, TEAL, RUST, MUTED, GRID = "#19333b", "#107568", "#b75134", "#526972", "#dfe7e7"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": INK, "axes.labelcolor": MUTED,
    "axes.titleweight": "bold", "axes.titlesize": 13, "axes.titlepad": 15,
    "axes.labelpad": 9, "axes.axisbelow": True, "axes.spines.top": False,
    "axes.spines.right": False, "axes.spines.left": False, "axes.spines.bottom": False,
    "xtick.major.size": 0, "ytick.major.size": 0, "svg.hashsalt": "mrt-daily",
})


def save(fig, name):
    IMAGES.mkdir(exist_ok=True, parents=True)
    for suffix in ["svg", "png"]:
        fig.savefig(IMAGES / f"{name}_en.{suffix}", dpi=240, bbox_inches="tight",
                    facecolor="white", pad_inches=.22, metadata={"Date": None} if suffix == "svg" else {})
    # Matplotlib leaves trailing blanks in multi-line SVG path attributes.
    svg = IMAGES / f"{name}_en.svg"
    lines = svg.read_text(encoding="utf-8").splitlines()
    svg.write_text("".join(line.rstrip()+"\n" for line in lines), encoding="utf-8", newline="\n")
    plt.close(fig)


def sequence():
    groups = pd.read_csv(DAILY / "association.csv").set_index("group")
    scores = pd.read_csv(DAILY / "scores.csv").query("part == 'autumn'").set_index("model")
    assert groups.at["eligible", "n"] == groups.drop("eligible").n.sum()
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 3.45), layout="constrained")
    fig.get_layout_engine().set(wspace=.11)
    rates = groups.loc[["forward", "reverse_only", "no_pair", "eligible"], "rate"] * 100
    a.barh(range(4), rates, color=[TEAL, "#68a499", "#a7babc", "#5b7484"], height=.55)
    a.set_yticks(range(4), ["Selected order", "Reverse only", "Neither", "All eligible"])
    for i, value in enumerate(rates):
        a.text(value+.6, i, f"{value:.2f}%", va="center", weight="bold" if i == 0 else "normal")
    a.set(xlim=(0, 40), ylim=(3.6, -.6), xticks=[0, 10, 20, 30, 40],
          xlabel="Share within each group (%)")
    a.set_title("High entries in the next hour", loc="left")
    a.grid(axis="x", color=GRID)
    values = scores.loc[["local", "system", "spatial", "pairs", "ordered"], "mae"]
    b.set_yticks(range(5), ["A   Station", "B   + Network", "C   + Neighbors",
                           "D   + Pairs", "E   + Order"])
    b.set(xlim=(58.88, 62.02), ylim=(4.6, -.6), xticks=[59, 60, 61, 62],
          xlabel=f"MAE over {scores.at['spatial','n']:,} station-hours (lower is better)")
    b.grid(axis="x", color=GRID)
    b.set_title("Next-hour count error", loc="left")
    for i, value in enumerate(values):
        color = TEAL if value == values.min() else MUTED
        b.scatter(value, i, s=90, color=color, zorder=3)
        b.text(value+.095, i, f"{value:.2f}", color=color, va="center",
               weight="bold" if value == values.min() else "normal")
    save(fig, "sequence_and_prediction")


def spatial():
    errors = pd.read_csv(DAILY / "station_mae.csv").set_index("site")
    gain = (errors.system-errors.spatial).sort_values(ascending=False)
    pts = pd.read_csv(DAILY / "october.csv").set_index("site")
    slope = pd.read_csv(DAILY / "moran.csv").set_index("month").at[10, "moran"]
    assert len(gain) == 119 and set(gain.index) == set(pts.index)
    assert abs((pts.z * pts.lag).mean() - slope) < 1e-6
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 3.95), layout="constrained")
    fig.get_layout_engine().set(wspace=.09)
    a.set_title("Effect of adding nearby stations", loc="left")
    a.bar(np.arange(len(gain)), gain, width=.83, color=np.where(gain > 0, TEAL, RUST))
    a.axhline(0, color=MUTED, lw=.85)
    a.set(xticks=[], xlim=(-1, len(gain)), ylim=(-1.85, 4.05),
          xlabel="119 stations, ranked by change in MAE", ylabel="MAE of B minus MAE of C (entries)")
    a.grid(axis="y", color=GRID)
    a.text(.08, .85, f"{(gain>0).sum()} improved", color=TEAL, transform=a.transAxes, weight="bold")
    a.text(.90, .092, f"{(gain<0).sum()} worsened", color=RUST, transform=a.transAxes, ha="right", weight="bold")
    b.set_title(f"October residuals    /    Moran’s I = {slope:.3f}", loc="left")
    b.axhline(0, color=GRID)
    b.axvline(0, color=GRID)
    b.scatter(pts.z, pts.lag, c=np.where(pts.z >= 0, RUST, "#3776a5"),
              edgecolor="white", alpha=.9, linewidth=.7, s=47)
    x = np.array([pts.z.min()-.1, pts.z.max()+.1])
    b.plot(x, slope*x, color=INK, lw=1.2)
    b.set(xlabel="Standardized station residual", ylabel="Mean of 5 nearest neighbors")
    save(fig, "station_errors")


def fireworks():
    cases = pd.read_csv(DAILY / "fireworks_counts.csv")
    assert cases.days.eq(6).all()
    hours = range(18, 24)
    counts = cases.pivot(index="station", columns="source_hour", values="high_days").loc[
        ["北門", "大橋頭站", "雙連", "民權西路"], list(hours)].to_numpy()
    fig, a = plt.subplots(figsize=(11.2, 3.05), layout="constrained")
    cmap = LinearSegmentedColormap.from_list("counts", ["#f0f5f5", "#8bc2b9", "#075e56"])
    a.imshow(counts, cmap=cmap, vmin=0, vmax=6, aspect="auto")
    a.set_xticks(range(6), [f"{h}:00" for h in hours])
    a.set_yticks(range(4), ["Beimen", "Daqiaotou", "Shuanglian", "Minquan W. Rd."])
    a.tick_params(axis="both", pad=9)
    for (r, c), v in np.ndenumerate(counts):
        a.text(c, r, str(v), ha="center", va="center", fontsize=13, weight="bold",
               color="white" if v >= 5 else INK)
    a.set_xticks(np.arange(.5, 5.6), minor=True)
    a.set_yticks(np.arange(.5, 3.6), minor=True)
    a.grid(which="minor", color="white", linewidth=2)
    a.tick_params(which="minor", size=0)
    a.set_title("Fireworks evenings with high entries    /    6 events in 2025–2026", loc="left")
    save(fig, "fireworks_hours")


if __name__ == "__main__":
    sequence()
    spatial()
    fireworks()
