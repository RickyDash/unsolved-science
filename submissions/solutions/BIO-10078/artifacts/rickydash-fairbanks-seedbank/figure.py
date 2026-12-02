"""Plot out-of-time forecast errors and the effect of species weighting."""

from argparse import ArgumentParser
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

parser = ArgumentParser(description=__doc__)
parser.add_argument("--scores", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
scores = json.loads(args.scores.read_text())
p = scores["primary"]
main = "#215c72"
sand = "#b06a29"
neutral = "#84918a"
fig, (a, b) = plt.subplots(1, 2, figsize=(11.35, 4.5), gridspec_kw={"width_ratios": [0.96, 1.18]})
fig.subplots_adjust(left=0.148, right=0.97, top=0.84, bottom=0.26, wspace=0.71)
for ax in (a, b):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#87918b")
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#e2e5e2", lw=0.7, zorder=0)
methods = ("curve", "last", "updated")
labels = ("Published curve", "Last census", "Updated curve")
a.set_title("Error at the five-year holdout", loc="left", fontsize=13, fontweight="bold", pad=16)
for i, m in enumerate(methods):
    x = p["equal_species"]["methods"][m]["mean_absolute_error"]
    y = p["equal_rows"]["methods"][m]["mean_absolute_error"]
    a.plot([x, y], [i, i], lw=1.3, color=neutral, zorder=2)
    a.scatter(x, i, c=main, s=55, zorder=3)
    a.scatter(y, i, c=sand, marker="s", s=45, zorder=3)
a.set(
    yticks=range(3),
    yticklabels=labels,
    ylim=(2.5, -0.5),
    xlim=(1.155, 1.36),
    xlabel="Mean absolute error (viable seeds per 100)",
)
a.xaxis.set_major_locator(MultipleLocator(0.05))
a.legend(
    handles=[
        Line2D([], [], marker="o", linestyle="", color=main, label="Equal species weight"),
        Line2D([], [], marker="s", linestyle="", color=sand, label="Equal table-row weight"),
    ],
    fontsize=9,
    frameon=False,
    loc="upper left",
    bbox_to_anchor=(-0.02, -0.26),
    handlelength=1,
)
b.set_title("Curve minus last-census error", loc="left", fontsize=13, fontweight="bold", pad=16)
contrast = "curve_minus_last"
point = p["equal_species"]["differences"][contrast]
b.axvline(0, color="#51615a", lw=1, ls="--")
lo, hi = scores["rounding_bounds"]["differences"][contrast]
b.hlines(0, lo, hi, color=neutral, lw=2, zorder=2)
b.plot([lo, hi], [0, 0], "|", color=neutral, ms=10)
b.scatter(point, 0, color=main, s=55, zorder=3)
for j, s in enumerate(("American dragonhead", "Marsh yellowcress"), 1):
    b.scatter(p["omit_one_species"][s][contrast], j, c=main, s=55, zorder=3)
b.set(
    yticks=range(3),
    yticklabels=("All 17 species", "Omit American\ndragonhead", "Omit marsh\nyellowcress"),
    ylim=(2.5, -0.5),
    xlim=(-0.50, 0.54),
    xlabel="Difference in mean absolute error (seeds per 100)",
)
b.xaxis.set_major_locator(MultipleLocator(0.2))
b.legend(
    handles=[Line2D([], [], color=neutral, lw=2, label="Conservative bounds from rounding")],
    frameon=False,
    loc="upper left",
    bbox_to_anchor=(-0.02, -0.26),
    fontsize=9,
    handlelength=1.5,
)
fig.savefig(args.out, dpi=155, facecolor="white", metadata={"Software": "Matplotlib"})
