"""Extract the published Hugo counts and the selected María tag cohort from pinned sources."""

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def obtain(folder, sources):
    folder.mkdir(parents=True, exist_ok=True)
    for src in sources:
        path = folder / src["filename"]
        if not path.exists():
            request = Request(
                src["url"],
                headers={"User-Agent": "Luquillo-field-forecast-source-replay/1.0"},
            )
            with TemporaryDirectory(dir=folder) as temp:
                tmp = Path(temp) / "download"
                with urlopen(request, timeout=90) as response, tmp.open("wb") as out:
                    while block := response.read(1024 * 1024):
                        out.write(block)
                with tmp.open("rb") as stream:
                    if (
                        hashlib.file_digest(stream, "sha256").hexdigest()
                        != src["sha256"]
                    ):
                        raise ValueError(
                            "Downloaded source digest differs: " + path.name
                        )
                tmp.replace(path)
        with path.open("rb") as stream:
            if (
                path.stat().st_size != src["bytes"]
                or hashlib.file_digest(stream, "sha256").hexdigest() != src["sha256"]
            ):
                raise ValueError("Unmatched pinned source: " + path.name)


def counts(pdf):
    text = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True)
    fragment = text.split("Supplementary Table 8.", 1)[1].split(
        "Supplementary Figure 1.", 1
    )[0]
    rows = []
    for label, alive, dead, proportion in re.findall(
        r"^\s*(Broken|Uprooted|Undamaged)\s+([\d,]+)\s+([\d,]+)\s+(0\.\d+)\s*$",
        fragment,
        re.M,
    ):
        a, d = int(alive.replace(",", "")), int(dead.replace(",", ""))
        if f"{d / (a + d):.2f}" != proportion:
            raise ValueError("Published proportion disagrees with its counts")
        rows.append(
            {
                "hugo_damage": label,
                "alive_1995": a,
                "dead_1995": d,
                "published_proportion": proportion,
            }
        )
    if [r["hugo_damage"] for r in rows] != ["Broken", "Uprooted", "Undamaged"]:
        raise ValueError("Historical count table incomplete")
    return rows


def read_members(path, metadata):
    out = {}
    with ZipFile(path) as archive:
        for key, expected in metadata["members"].items():
            raw = archive.read("Data Respository/" + key)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Archive member differs: " + key)
            if key.endswith(".csv"):
                out[key] = list(
                    csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
                )
    return out


def eligible(row):
    return (
        row["DamageType"] in {"Break", "Uprooting"}
        and float(row["DBH"]) >= 10
        and row["Status"] in {"0", "1"}
    )


def field_row(row, source):
    age = float(row["YrsBetweenCensus"])
    if not math.isfinite(age) or age <= 0 or not row["Tag"] or not row["sp"]:
        raise ValueError("Invalid fields for tree " + row["Tag"])
    return {
        "tag": row["Tag"],
        "species": row["sp"],
        "injury": row["DamageType"],
        "dead": int(row["Status"]),
        "years": row["YrsBetweenCensus"],
        "dbh_cm": row["DBH"],
        "growth_recorded": int(row["rel.gr"] not in {"", "NA", "NaN"}),
        "source": source,
    }


def extract(folder, out):
    out.mkdir(exist_ok=True, parents=True)
    meta = json.loads((Path(__file__).resolve().parent / "sources.json").read_text())
    obtain(folder, meta["datasets"])
    history = counts(folder / "hugo-supplement.pdf")
    write_csv(out / "hugo-counts.csv", history[0].keys(), history)
    tables = read_members(folder / "Version2.zip", meta)
    main = tables["DelayedMortalityCandidateTrees.csv"]
    supp = tables["DelayedMortalityCandidateTreesandPalms.csv"]
    tags = {r["Tag"] for r in main}
    if len(tags) != len(main):
        raise ValueError("Duplicate primary tags")
    repeats = Counter(r["Tag"] for r in supp)
    cohort = [field_row(r, "primary") for r in main if eligible(r)]
    palms = [r for r in supp if r["sp"] == "PREMON" and eligible(r)]
    cohort.extend(
        field_row(r, "supplementary_palm")
        for r in palms
        if r["Tag"] not in tags and repeats[r["Tag"]] == 1
    )
    cohort.sort(key=lambda r: (r["source"], r["tag"]))
    if len({r["tag"] for r in cohort}) != len(cohort):
        raise ValueError("Duplicate analysis tag")
    write_csv(out / "maria-cohort.csv", cohort[0].keys(), cohort)
    qa = {
        "primary_source_rows": len(main),
        "primary_distinct_tags": len(tags),
        "primary_all_damage": dict(Counter(r["DamageType"] for r in main)),
        "primary_severe_missing_status": sum(
            r["DamageType"] in {"Break", "Uprooting"} and r["Status"] not in {"0", "1"}
            for r in main
        ),
        "supplement_rows": len(supp),
        "supplement_distinct_tags": len(repeats),
        "supplement_repeated_tag_ids": sum(n > 1 for n in repeats.values()),
        "eligible_supplement_palm_records_before_tag_checks": len(palms),
        "included_sources": dict(Counter(r["source"] for r in cohort)),
    }
    (out / "coverage.json").write_text(json.dumps(qa, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    extract(args.cache, args.output)
