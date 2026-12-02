"""Draw paired held-out score differences and forecast calibration from the archived results."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--results", type=Path, default=Path("results/results.json"))
parser.add_argument("--out", type=Path, default=Path("sunflower-return.png"))
args = parser.parse_args()
r = json.loads(args.results.read_text())["holdout"]
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": "#293541",
    }
)
fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.0), layout="constrained")
blue, brown = "#166883", "#945323"
ax = axes[0]
for arm, color, marker, label, offset in [
    ("control", brown, "o", "Control", -0.13),
    ("snow.removal", blue, "D", "Snow removal", 0.13),
]:
    points = sorted(
        (v["pair"], v["damage_minus_base_brier"]) for v in r["by_plot"].values() if v["arm"] == arm
    )
    pairs, changes = zip(*points)
    ax.scatter(changes, np.array(pairs) + offset, color=color, marker=marker, label=label, s=34, zorder=3)
ax.axvline(0, color="#58636c", linewidth=1, linestyle="--")
ax.grid(axis="x", alpha=0.18)
ax.set(
    yticks=r["complete_pairs"],
    ylabel="Field plot pair",
    xlabel="Brier score with damage minus score without",
    title="Forecast error in each plot",
)
ax.invert_yaxis()
ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.08), ncol=2, frameon=False)
ax = axes[1]
groups = ["Control", "Snow removal", "Both arms"]
data = [r["by_arm"]["control"], r["by_arm"]["snow.removal"], r["primary"]]
for key, label, color, marker, offset in [
    ("observed", "Observed", "#222d36", "s", -0.17),
    ("size_stalks_predicted", "Size + stalks", "#93836c", "o", 0),
    ("plus_damage_predicted", "Adding damage", blue, "D", 0.17),
]:
    ax.scatter(
        [v[key] for v in data],
        np.arange(3) + offset,
        s=37,
        marker=marker,
        color=color,
        label=label,
        zorder=3,
    )
ax.grid(axis="x", alpha=0.18)
ax.set(
    yticks=range(3),
    yticklabels=groups,
    ylim=(2.5, -0.55),
    xlim=(0.35, 0.94),
    xlabel="Probability of flowering again",
    title="Observed and predicted return",
)
ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
ax.legend(
    loc="lower left",
    bbox_to_anchor=(-0.04, 1.08),
    ncol=3,
    frameon=False,
    fontsize=8,
    handletextpad=0.25,
    columnspacing=0.85,
)
fig.savefig(args.out, dpi=160)
