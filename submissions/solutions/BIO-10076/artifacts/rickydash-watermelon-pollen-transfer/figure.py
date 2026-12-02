"""Draw held-out medians and the change in absolute forecast error for each protocol."""

import argparse
import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--input", type=Path, default=Path("results/cells.csv"))
p.add_argument("--out", type=Path, default=Path("pollen-transfer.png"))
args = p.parse_args()
with args.input.open(newline="") as f:
    cells = list(csv.DictReader(f))
observed_color, forecast_color, increase_color = "#26353f", "#086e75", "#a14d2d"
fig, (cal, diff) = plt.subplots(
    1, 2, figsize=(10.5, 4.15), gridspec_kw={"width_ratios": [1.25, 1]}, layout="constrained"
)
fig.suptitle(
    "Pollen after one honeybee visit to a watermelon flower", x=0.02, ha="left", fontsize=15, weight="bold"
)
labels = []
for idx, c in enumerate(cells):
    yr, site = c["year"], c["farm"]
    arm = "Nectar retained" if c["protocol"] == "control" else "Nectar extracted"
    labels.append(f"{yr} · farm {site}\n{arm} (n = {c['observed_n']})")
    obs, target, change = map(
        float, (c["observed_median"], c["local_protocol_forecast"], c["protocol_minus_pooled"])
    )
    cal.plot([obs, target], [idx, idx], color="#c1c9ce", lw=1.5, zorder=1)
    cal.scatter(target, idx, color=forecast_color, marker="D", s=40, zorder=3)
    cal.scatter(obs, idx, color=observed_color, marker="o", s=37, zorder=4)
    color = forecast_color if change < 0 else increase_color
    diff.hlines(idx, min(0, change), max(0, change), color=color, lw=3)
    diff.scatter(change, idx, color=color, s=35, zorder=3)
    diff.annotate(
        f"{change:+.2f}",
        (change, idx),
        xytext=(-6 if change < 0 else 6, 0),
        textcoords="offset points",
        ha="right" if change < 0 else "left",
        va="center",
        fontsize=9,
    )
cal.axvline(21, color="#907a59", lw=1.1, ls="--", zorder=1)
cal.set(
    yticks=range(4),
    yticklabels=labels,
    xlabel="Median grains per stigma",
    xlim=(0, 110),
    title="Measurements and fixed forecasts",
)
cal.legend(
    handles=[
        Line2D([], [], marker="o", ls="", color=observed_color, label="Observed"),
        Line2D([], [], marker="D", ls="", color=forecast_color, label="2011 protocol"),
        Line2D([], [], color="#907a59", ls="--", label="Published 21"),
    ],
    loc="lower left",
    bbox_to_anchor=(-0.01, -0.30),
    ncol=3,
    fontsize=8.3,
    frameon=False,
    handletextpad=0.30,
    columnspacing=0.8,
)
diff.axvline(0, color="#687078", ls="--", lw=1)
diff.set(
    yticks=[],
    xlabel="Protocol-specific minus pooled MAE\n(grains per stigma)",
    xlim=(-9.5, 3.2),
    title="Change in held-out error",
)
for ax in (cal, diff):
    ax.set_ylim(3.55, -0.55)
    ax.grid(axis="x", alpha=0.15)
    ax.spines[["top", "right"]].set_visible(False)
fig.savefig(args.out, dpi=160)
