"""Check whether simple laboratory speech tests bracket personal hearing-aid benefit."""

import argparse
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
from scipy.stats import binomtest

SCENES = ("S0N0", "S0N90", "LivingRoom1", "LivingRoom2", "Pub", "Underground")
SEED = 10054
DRAWS = 9999


def ensure_sources(folder, fetch):
    manifest = json.loads(Path(__file__).with_name("repro.json").read_text())
    folder.mkdir(parents=True, exist_ok=True)
    for src in manifest["datasets"]:
        file = folder / src["name"]
        if fetch and not file.exists():
            with urlopen(src["url"], timeout=45) as f:
                contents = f.read()
            if sha256(contents).hexdigest() != src["sha256"]:
                raise ValueError("Downloaded source checksum mismatch for " + file.name)
            file.write_bytes(contents)
        if sha256(file.read_bytes()).hexdigest() != src["sha256"]:
            raise ValueError("Source checksum mismatch for " + file.name)


def read_sql(folder):
    with ZipFile(folder / "sql.zip") as outer:
        with ZipFile(BytesIO(outer.read("SQL files/databasehearingresearch.zip"))) as inner:
            content = inner.read(
                "databasehearingresearch/databasehearingresearch_olsa_srt_values.sql"
            ).decode()
    layout = re.search(r"CREATE TABLE .*?\((.*?)PRIMARY KEY", content, re.S).group(1)
    quote = chr(96)
    fields = re.findall(quote + r"(\w+)" + quote + r"\s+(?:int|decimal)", layout)
    indices = [fields.index(s + "_SRT" + ending) for ending in ("", "_aided") for s in SCENES]
    (statement,) = [s for s in content.splitlines() if s.startswith("INSERT INTO ")]
    seen, people, matrix, availability = set(), [], [], []
    for text in re.findall(r"\(([^()]*)\)", statement):
        row = text.split(",")
        assert len(row) == len(fields)
        key = int(row[fields.index("VP_ID")])
        if key in seen:
            raise ValueError("Duplicate participant key")
        seen.add(key)
        values = [None if row[i] == "NULL" else Decimal(row[i]) * 10 for i in indices]
        if any(v is not None and v != int(v) for v in values):
            raise ValueError("Unexpected table precision")
        count = sum(values[i] is not None and values[i + 6] is not None for i in range(6))
        availability.append(count)
        if count == 6:
            people.append(key)
            matrix.append([int(values[i] - values[i + 6]) for i in range(6)])
    if any(0 < n < 6 for n in availability):
        raise ValueError("Partial paired conditions require a missing-data analysis")
    order = np.argsort(people)
    return np.asarray(matrix, dtype=int)[order], len(seen), availability.count(0)


def rmse(gains, weights):
    """Refit every fold with all copies of its participant removed from training."""
    x = gains[:, :2].mean(axis=1) / 10
    y = gains[:, 2:] / 10
    n = weights.sum(axis=1)
    xbar = (weights @ x) / n
    ybar = (weights @ y) / n[:, None]
    xc = x[None, :] - xbar[:, None]
    yc = y[None, :, :] - ybar[:, None, :]
    wx = weights * xc
    variance = (wx * xc).sum(axis=1)
    if np.any(variance < 1e-10):
        raise ValueError("Degenerate calibration sample")
    slope = (wx @ y) / variance[:, None]
    intercept_leverage = weights / n[:, None]
    linear_leverage = intercept_leverage + (wx * xc) / variance[:, None]
    if np.max(linear_leverage) > 1 - 1e-9:
        raise ValueError("Rank deficient after leaving a participant out")
    # Residual for leaving out a weighted row is its fitted residual divided by 1-h.
    errors = [
        -yc / (1 - intercept_leverage[:, :, None]),
        (xc[:, :, None] - yc) / (1 - intercept_leverage[:, :, None]),
        (xc[:, :, None] * slope[:, None, :] - yc) / (1 - linear_leverage[:, :, None]),
    ]
    squared = np.stack([(weights[:, :, None] * e**2).sum(axis=1) / n[:, None] for e in errors], axis=1)
    return np.sqrt(squared.mean(axis=2)), np.sqrt(squared)


def analyze(gains):
    n = len(gains)
    low, high = gains[:, :2].min(axis=1), gains[:, :2].max(axis=1)
    complex_gain = gains[:, 2:]
    below = complex_gain < low[:, None]
    above = complex_gain > high[:, None]
    inside = ~(below | above)
    misses = np.maximum(0, np.maximum(low[:, None] - complex_gain, complex_gain - high[:, None]))
    worst = misses.max(axis=1)
    all_four = int(np.sum(worst == 0))
    exact = binomtest(all_four, n).proportion_ci(0.95)
    rng = np.random.default_rng(SEED)
    draws = rng.integers(0, n, size=(DRAWS, n))
    weights = np.zeros((DRAWS, n), dtype=int)
    np.add.at(weights, (np.arange(DRAWS)[:, None], draws), 1)
    all_models, by_scene = rmse(gains, np.ones((1, n)))
    all_models, by_scene = all_models[0], by_scene[0]
    simulated = np.concatenate([rmse(gains, block)[0] for block in np.array_split(weights, 20)])
    return dict(
        participants=n,
        means_benefit_db=(gains.mean(axis=0) / 10).tolist(),
        benefit_correlations=np.corrcoef(gains.T).tolist(),
        standard_second_lower=int(np.sum(gains[:, 1] < gains[:, 0])),
        standard_equal=int(np.sum(gains[:, 1] == gains[:, 0])),
        counts_inside_by_scene=inside.sum(axis=0).tolist(),
        scene_observations_inside=int(inside.sum()),
        counts_below_by_scene=below.sum(axis=0).tolist(),
        counts_above_by_scene=above.sum(axis=0).tolist(),
        distribution_number_inside=np.bincount(inside.sum(axis=1), minlength=5).tolist(),
        average_participant_coverage_percent=100 * inside.mean(),
        mean_coverage_bootstrap_95_percent=np.quantile(
            100 * inside.mean(axis=1)[draws].mean(axis=1), [0.025, 0.975]
        ).tolist(),
        all_four_inside=all_four,
        all_four_95_percent=[100 * exact.low, 100 * exact.high],
        worst_excursion_median_db=float(np.median(worst) / 10),
        worst_excursion_p90_db=float(np.quantile(worst, 0.9) / 10),
        people_all_four_within_2db=int(np.sum(worst <= 20)),
        scene_observations_within_2db=int(np.sum(misses <= 20)),
        rmse_db=dict(
            zip(
                ("scene_mean", "personal_midpoint_with_offset", "personal_midpoint_fitted"),
                all_models.tolist(),
            )
        ),
        rmse_by_scene_db=dict(
            zip(
                ("scene_mean", "personal_midpoint_with_offset", "personal_midpoint_fitted"),
                by_scene.tolist(),
            )
        ),
        rmse_reduction_db=(all_models[0] - all_models[1:]).tolist(),
        rmse_reduction_bootstrap_95_db=np.quantile(
            simulated[:, [0]] - simulated[:, 1:], [0.025, 0.975], axis=0
        ).T.tolist(),
    )


def rounded(v):
    if isinstance(v, dict):
        return {k: rounded(x) for k, x in v.items()}
    if isinstance(v, list):
        return [rounded(x) for x in v]
    return round(float(v), 8) if isinstance(v, (float, np.floating)) else v


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    ensure_sources(args.source_dir, args.fetch)
    gains, total, unaided_only = read_sql(args.source_dir)
    result = {
        "published_SQL": analyze(gains),
        "available_people": total,
        "only_unaided": unaided_only,
        "conditions_in_order": list(SCENES),
    }
    args.out.write_text(json.dumps(rounded(result), indent=2, sort_keys=True) + "\n")
