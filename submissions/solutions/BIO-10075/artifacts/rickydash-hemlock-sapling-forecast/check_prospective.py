"""Synthetic trial checks. No observations from independent forests are included."""
from copy import deepcopy

from prospective import AGES, TERRAIN_PLOT, score, templates


def check():
    figure = templates()
    fixed = {(int(r["plot"]), int(r["step"])): float(r["density"])
             for r in figure if r["series"] == "model"}

    def network(improve):
        rows = []
        for i, yes in enumerate(improve):
            for terrain, plot in TERRAIN_PLOT.items():
                row = {"forest": f"F{i}", "stand": f"F{i}-{terrain}", "terrain": terrain,
                       "area_m2": "900", "fence": "unfenced",
                       "hemlock_basal_percent": "72", "removed_basal_percent": "67", "n8": "200"}
                for age in AGES:
                    n = round(fixed[plot, age + 2] * 0.09) if yes else 200
                    row[f"n{age}"] = str(n)
                rows.append(row)
        return rows

    positive = network([True] * 4)
    assert score(positive, figure)["status"] == "met"
    assert score(network([False] * 4), figure)["status"] == "falsified"
    assert score(network([True] * 3 + [False]), figure)["status"] == "met"
    assert score(network([True] * 2 + [False] * 2), figure)["status"] == "falsified"
    unbalanced = positive + [dict(positive[0], stand=f"extra{i}") for i in range(12)]
    assert (score(unbalanced, figure)["median_forest_gain_stems_ha"]
            == score(positive, figure)["median_forest_gain_stems_ha"])
    for records in ([], positive[:-1], positive[:-2], positive + [positive[0]]):
        assert score(records, figure)["status"] == "inconclusive"
    for field, bad in (("n12", ""), ("n14", "nan"), ("n18", "-2"), ("n8", "2.2"),
                       ("terrain", "slope"), ("fence", ""), ("hemlock_basal_percent", "50"),
                       ("removed_basal_percent", "59"), ("area_m2", "500"), ("forest", "")):
        invalid = deepcopy(positive)
        invalid[-1][field] = bad
        assert score(invalid, figure)["status"] == "inconclusive"
    print("19 synthetic prospective checks passed.")


if __name__ == "__main__":
    check()
