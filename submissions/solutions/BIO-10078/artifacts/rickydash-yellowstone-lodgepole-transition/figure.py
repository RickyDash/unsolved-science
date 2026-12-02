"""Plot observed annual stand-density changes against the published earlier breakpoint."""

import argparse
import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedFormatter, FixedLocator


def draw(table, destination):
    with table.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    fig, ax = plt.subplots(figsize=(7.4, 4.3), layout="constrained")
    ax.axhline(0, linewidth=0.9, color="#6c7071")
    for above, color, marker in [("0", "#216c78", "o"), ("1", "#a3491a", "D")]:
        subset = [r for r in rows if r["above_published_break"] == above]
        ax.scatter(
            [float(r["age25_stems_ha"]) / 1000 for r in subset],
            [float(r["annual_change"]) / 1000 for r in subset],
            color=color,
            marker=marker,
            edgecolor="white",
            linewidth=0.7,
            s=54,
            zorder=3,
        )
    ax.axvline(72.177, linewidth=1.05, color="#575b60", linestyle="--")
    ax.text(
        74.1,
        -7.3,
        "Earlier breakpoint\n72,177 stems/ha",
        ha="left",
        va="center",
        fontsize=9,
        color="#45494d",
    )
    ax.set(
        xscale="log",
        xlim=(1.05, 480),
        ylim=(-15.3, 1.7),
        xlabel="Starting density (thousand stems/ha, log scale)",
        ylabel="Net change (thousand stems/ha/year)",
    )
    ticks = [2, 5, 10, 20, 50, 100, 200, 400]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FixedFormatter([str(t) for t in ticks]))
    ax.set_yticks([-15, -10, -5, 0])
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(destination, dpi=170, metadata={"Software": "Yellowstone lodgepole density analysis"})
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    draw(args.table, args.destination)
