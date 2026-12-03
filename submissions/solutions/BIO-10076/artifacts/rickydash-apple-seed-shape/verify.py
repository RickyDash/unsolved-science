"""Check the complete high-resolution cohort, each exterior and its group contrast."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from replicate_shape import independent


def table(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def check(root):
    source_roster = root / "input/roster.csv"
    normalized = source_roster.read_bytes().replace(b"\r\n", b"\n")
    registered_sha = hashlib.sha256(normalized.replace(b"\n", b"\r\n")).hexdigest()
    assert (
        registered_sha
        == "8566236a1104170ae43a94253c20da550ec88d976f62aae734967f8796b6d008"
    )
    roster = table(source_roster)
    shape = table(root / "input/shape.csv")
    report = json.loads((root / "results/scores.json").read_text())
    scored = {int(r["apple"]): r["class"] for r in roster if r["class"] in {"C", "F"}}
    assert len(roster) == len({int(r["apple"]) for r in roster}) == 104
    assert not {9, 65, 120} & {int(r["apple"]) for r in roster}
    assert all(
        r["dense_CT"] == r["raw_photo"] == r["class"]
        for r in roster
        if r["class"] in {"C", "F"}
    )
    assert len(shape) == len(scored) and {int(r["apple"]) for r in shape} == set(scored)
    # Derive final classifications independently from the recorded grades.
    dense_count = photo_count = 0
    for row in roster:
        initial = (row["P"], row["X"])
        dense, color = row["dense_CT"], row["raw_photo"]
        if initial[0] == initial[1] and initial[0] in {"L", "H"}:
            assert not dense and not color
            derived = "outside"
        else:
            assert dense in {"C", "F", "L", "H", "U"}
            dense_count += 1
            photo_count += bool(color)
            if "C" in initial or "F" in initial or initial == ("U", "U"):
                assert color in {"C", "F", "L", "H", "U"}
            if dense in {"C", "F"} and color == dense:
                derived = dense
            elif dense in {"L", "H"} and (color or initial[0]) == dense:
                derived = "outside"
            else:
                derived = "unresolved"
        assert derived == row["class"]
    fingerprints = {}
    for method, expected in [
        ("P", "365ace081e3e59fdd3840dd03f43f5b09850edcad6b676fa7c92fe6501fae675"),
        ("X", "947d5f2b7d345c4d77b86ac7cbab2d70ed44c566bab34a9aaa519c363d682770"),
    ]:
        ordered = sorted(roster, key=lambda r: r[method + "_id"])
        raw = "".join(
            f"{r[method + '_id']} {r[method]} {r[method + '_note']}\n" for r in ordered
        )
        got = hashlib.sha256(raw.encode()).hexdigest()
        assert got == expected
        fingerprints[method] = got
    error = 0.0
    planes = 0
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        with ZipFile(root / "input/exterior-masks.zip") as source:
            for name in source.namelist():
                parts = Path(name).parts
                assert (
                    len(parts) == 2 and parts[0].isdigit() and int(parts[0]) in scored
                )
                assert Path(parts[1]).stem.isdigit() and Path(parts[1]).suffix == ".png"
                dst = work / name
                dst.parent.mkdir(exist_ok=True)
                dst.write_bytes(source.read(name))
                planes += 1
        for row in shape:
            folder = work / row["apple"]
            fine = independent(folder, 8)
            coarse = independent(folder, 16)["primary"]
            assert len(list(folder.glob("*.png"))) == int(row["ct_levels"])
            for key, value in {**fine, "coarse": coarse}.items():
                error = max(error, abs(value - float(row[key])))
    assert error < 2e-10
    db = sqlite3.connect(":memory:")
    db.execute(
        "CREATE TABLE observations (metric TEXT, fruit INTEGER, class TEXT, val REAL)"
    )
    diffs = 0
    pair_scores = 0
    max_delta = 0.0
    for label, reference in report["measurement_summaries"].items():
        db.executemany(
            "INSERT INTO observations VALUES (?, ?, ?, ?)",
            [
                (label, int(r["apple"]), scored[int(r["apple"])], float(r[label]))
                for r in shape
            ],
        )
        stats = {
            c: (n, mu, vmin, vmax)
            for c, n, mu, vmin, vmax in db.execute(
                "SELECT class,COUNT(*),AVG(val),MIN(val),MAX(val) FROM observations WHERE metric=? GROUP BY class",
                (label,),
            )
        }
        assert (
            stats["C"][0] == reference["C"]["n"]
            and stats["F"][0] == reference["F"]["n"]
        )
        gap = stats["F"][1] - stats["C"][1]
        max_delta = max(max_delta, abs(gap - reference["mean_F_minus_C"]))
        diffs += 1
        for cls, (n, mu, lo, hi) in stats.items():
            assert (
                max(
                    abs(v - reference[cls][k])
                    for v, k in [(mu, "mean"), (lo, "minimum"), (hi, "maximum")]
                )
                < 1e-10
            )
        n, w, t = db.execute(
            """SELECT count(*),sum(f.val>c.val),sum(f.val=c.val)
                FROM observations f JOIN observations c ON f.metric=c.metric
                WHERE f.metric=? AND f.class='F' AND c.class='C'""",
            (label,),
        ).fetchone()
        assert (
            n == reference["cross_class_pairs"]
            and w == reference["F_higher"]
            and t == reference["ties"]
        )
        assert math.isclose((w + 0.5 * t) / n, reference["P_F_higher_ties_half"])
        pair_scores += n
    db.close()
    assert max_delta < 2e-10
    return {
        "fruit_classifications": len(roster),
        "paired_image_readings": 2 * len(roster),
        "raw_CT_core_readings": dense_count,
        "raw_color_core_readings": photo_count,
        "blind_score_sha256": fingerprints,
        "preregistered_roster_sha256_CRLF": registered_sha,
        "repository_roster_sha256_LF": hashlib.sha256(normalized).hexdigest(),
        "included_fruit": len(scored),
        "CT_sections": planes,
        "independent_exterior_ratios": len(scored) * 5,
        "maximum_exterior_difference": error,
        "SQL_contrasts": diffs,
        "SQL_pairwise_comparisons": pair_scores,
        "maximum_SQL_delta_difference": max_delta,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, default=Path(__file__).resolve().parent)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    rendered = json.dumps(check(args.bundle), indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered)
    else:
        print(rendered, end="")
