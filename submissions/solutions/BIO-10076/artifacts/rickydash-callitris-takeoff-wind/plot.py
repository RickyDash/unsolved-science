"""Plot out-of-spring errors measured in metres."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def draw(scores, output):
    results = json.loads(scores.read_text())["primary"]["panels"]
    panels = ["later", "summer", "autumn"]
    rows = np.array([2, 1, 0])
    models = [
        ("peer_m", "Other seeds’ mean wind", "#3c5674", "s", .14),
        ("individual_m", "Individual takeoff wind", "#ad5120", "o", 0),
        ("calibrated_m", "Spring-fitted adjustment", "#13746c", "D", -.14),
    ]
    fig, ax = plt.subplots(figsize=(7.8, 4.4))
    fig.subplots_adjust(left=.27, right=.96, top=.72, bottom=.22)
    fig.text(.035, .94, "Wind readings and first-landing prediction error", fontsize=16, weight="bold")
    fig.text(.035, .875, "Callitris verrucosa  •  Hincks Wilderness Protection Area, 2012", fontsize=10, color="#394951")
    for key, label, color, marker, offset in models:
        xs = [results[p]["errors"][key]["rmse_m"] for p in panels]
        ax.scatter(xs, rows+offset, marker=marker, color=color, s=56, label=label, zorder=3)
    for y in (0.5,1.5):
        ax.axhline(y, lw=.7, color="#d9dfe1")
    ax.set_yticks(rows, ["Summer and autumn\n719 landings", "Summer\n360 landings", "Autumn\n359 landings"])
    ax.set_ylim(-.42,2.42)
    ax.set_xlim(.94,1.14)
    ax.set_xticks(np.arange(.94,1.141,.04))
    ax.set_xlabel("Root mean squared error (m)    •    Lower values indicate closer predictions", fontsize=10, labelpad=9)
    ax.grid(axis="x", color="#dae0e1", lw=.7)
    ax.spines[["top","right","left"]].set_visible(False)
    ax.spines["bottom"].set_color("#8d9ba0")
    ax.tick_params(axis="y", length=0, pad=13)
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower left", bbox_to_anchor=(.026,.749), ncol=3, frameon=False,
               fontsize=9.5, handletextpad=.25, columnspacing=1.2)
    fig.text(.035,.045,"Errors give equal weight to seasons, locations, heights and eligible field dates within height.",fontsize=9,color="#394951")
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, facecolor="white", metadata={"Software":"Matplotlib"})
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    draw(args.scores, args.output)
