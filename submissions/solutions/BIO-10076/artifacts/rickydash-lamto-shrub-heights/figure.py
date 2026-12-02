"""Draw the linkage coverage and held-out differences for the two record sets."""

from argparse import ArgumentParser
from collections import Counter
from csv import DictReader
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator

parser = ArgumentParser(description=__doc__)
parser.add_argument("--results", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
with (args.results / "linkage.csv").open() as stream:
    counts = Counter((p["site"], p["status"]) for p in DictReader(stream))
scores = json.loads((args.results / "scores.json").read_text())["cohorts"]
codes = ("DSS", "OSS", "WS")
labels = ("Dense shrubby", "Open shrubby", "Woody")
ink = "#283533"
primary = "#17635c"
inferred = "#bc7228"
unknown = "#d4d6d1"
fig, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.6), gridspec_kw={"width_ratios": [0.91, 1.2]})
fig.subplots_adjust(left=0.142, right=0.974, bottom=0.29, top=0.82, wspace=0.49)
for axis in (left, right):
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.spines["bottom"].set_color("#88908b")
    axis.tick_params(axis="both", labelcolor=ink)
    axis.tick_params(axis="y", length=0)
left.set_title("Harvest records linked to stems", fontsize=13, loc="left", fontweight="bold", pad=14)
for i, site in enumerate(codes):
    start = 0
    for field, color in (("same_id", primary), ("geometry_only", inferred), ("unresolved", unknown)):
        n = counts[site, field]
        left.barh(i, n, left=start, color=color, height=0.49)
        if n >= 3:
            left.text(
                start + n / 2,
                i,
                str(n),
                ha="center",
                va="center",
                color="white" if field != "unresolved" else ink,
                fontsize=10,
            )
        start += n
left.set(
    yticks=range(3),
    yticklabels=labels,
    ylim=(2.65, -0.63),
    xlim=(0, 30),
    xticks=(0, 10, 20, 30),
    xlabel="Harvested shrubs",
)
left.legend(
    handles=[
        Patch(facecolor=primary, label="ID and geometry agree"),
        Patch(facecolor=inferred, label="Geometry only"),
        Patch(facecolor=unknown, label="Unresolved"),
    ],
    loc="upper left",
    bbox_to_anchor=(-0.02, -0.25),
    frameon=False,
    fontsize=8.8,
    ncol=1,
    handlelength=1,
)
right.set_title("Change in held-out prediction error", fontsize=13, loc="left", fontweight="bold", pad=14)
right.axvline(0, color="#6a716c", lw=1, ls="--")
right.axhline(2.52, color="#dadeda", lw=0.8, zorder=0)
for cohort, color, marker, dy in (("same_id", primary, "o", -0.10), ("all_unique", inferred, "s", 0.10)):
    folds = scores[cohort]["site"]
    changes = [folds["held_out"][k]["paired_one_minus_all"] for k in codes] + [
        folds["equal_group"]["paired_one_minus_all"]
    ]
    right.scatter(changes, [i + dy for i in range(4)], color=color, marker=marker, s=48, zorder=2)
right.set(
    yticks=range(4),
    yticklabels=(*labels, "Equal-type mean"),
    xlim=(-0.055, 0.053),
    ylim=(3.55, -0.55),
    xlabel="One-height minus all-height mean absolute log error",
)
right.xaxis.set_major_locator(MultipleLocator(0.02))
right.legend(
    handles=[
        Line2D([], [], color=primary, marker="o", ls="", label="ID and geometry (35 shrubs)"),
        Line2D(
            [], [], color=inferred, marker="s", ls="", label="Including geometry-only links (87 shrubs)"
        ),
    ],
    loc="upper left",
    bbox_to_anchor=(-0.02, -0.25),
    frameon=False,
    fontsize=8.8,
    handlelength=1,
)
fig.savefig(args.out, dpi=155, facecolor="white", metadata={"Software": "Matplotlib"})
