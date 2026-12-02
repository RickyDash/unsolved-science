"""Plot the final per-plant and per-footprint contrasts from the paired field data."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def draw(input_file, destination):
    with input_file.open(newline="") as source:
        rows = [r for r in csv.DictReader(source) if r["arm"] == "C" and r["census"] == "T59"]
    fig, ax = plt.subplots(figsize=(7.1, 4.4), layout="constrained")
    ax.axhline(0, color="#555555", linewidth=0.9)
    ax.axvline(0, color="#777777", linewidth=0.8, linestyle="--")
    for group, name, marker, color in (
        ("A", "Under an adult of another family", "o", "#a84b10"),
        ("H", "Under an adult of the same species", "^", "#176775"),
    ):
        subset = [r for r in rows if r["neighborhood"] == group]
        ax.scatter(
            [float(r["survival_difference_pp"]) for r in subset],
            [int(r["count_difference"]) for r in subset],
            label=name,
            marker=marker,
            s=48,
            color=color,
            edgecolor="white",
            linewidth=0.6,
            zorder=3,
        )
    for row in rows:
        if row["site"] in ("A1", "A4"):
            ax.annotate(
                row["site"],
                (float(row["survival_difference_pp"]), int(row["count_difference"])),
                xytext=(6, -11 if row["site"] == "A1" else 6),
                textcoords="offset points",
                fontsize=9,
                color="#333333",
            )
    ax.set(
        xlim=(-90, 72),
        ylim=(-8.4, 11),
        xlabel="Higher minus lower planting level in survival (percentage points)",
        ylabel="Higher minus lower planting level\n(living seedlings per plot)",
    )
    ax.set_yticks([-6, -3, 0, 3, 6, 9])
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    fig.savefig(destination, dpi=180, metadata={"Software": "Lambir seedling-density analysis"})
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paired_file", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    draw(args.paired_file, args.destination)
