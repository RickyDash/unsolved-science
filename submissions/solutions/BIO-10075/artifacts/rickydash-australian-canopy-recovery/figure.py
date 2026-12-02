"""Plot paired differences in absolute error when the entire named site was held out."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator


def plot(source, target):
    data = json.loads(source.read_text())
    scores = data["by_held_site"]
    ranked = sorted(scores, key=lambda k: scores[k]["augmented_minus_canopy_mae"])
    names = [k.split(",")[0].replace("Nature Reserve", "NR") for k in ranked]
    values = [scores[k]["augmented_minus_canopy_mae"] for k in ranked]
    names.append("Ten-site mean")
    values.append(data["held_site"]["augmented_minus_canopy_mae"])
    with plt.rc_context({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.spines.left": False, "axes.edgecolor": "#b6c1bd"}):
        fig, ax = plt.subplots(figsize=(7.2, 5.3), layout="constrained")
        y = list(range(len(values)))
        ax.axvline(0, color="#515d59", linewidth=1)
        ax.axhline(len(y)-1.5, color="#c5cfc9", linewidth=0.8)
        for i, v in enumerate(values):
            color = "#18352f" if i == len(y)-1 else ("#267368" if v < 0 else "#a95736")
            ax.plot([0, v], [i, i], color=color, linewidth=1.7)
            ax.scatter(v, i, color=color, marker="D" if i == len(y)-1 else "o", s=35, zorder=3)
        ax.set_yticks(y, labels=names)
        ax.invert_yaxis()
        ax.set_xlim(-4.5, 4.5)
        ax.xaxis.set_major_locator(MultipleLocator(1))
        ax.grid(axis="x", color="#dce3de", linewidth=0.5)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0, pad=8)
        ax.get_yticklabels()[-1].set_fontweight("bold")
        ax.set_title("Branch hydraulics and canopy forecast error", loc="left",
                     fontsize=12, weight="bold", pad=12)
        ax.set_xlabel("Change in mean absolute error (percentage points)\nNegative values favor adding branch conductivity loss", labelpad=8)
        fig.savefig(target, dpi=165, facecolor="white", metadata={"Software":"Matplotlib"})
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path, default=Path("results/scores.json"))
    parser.add_argument("--out", type=Path, default=Path("site-errors.png"))
    options = parser.parse_args()
    plot(options.scores, options.out)
