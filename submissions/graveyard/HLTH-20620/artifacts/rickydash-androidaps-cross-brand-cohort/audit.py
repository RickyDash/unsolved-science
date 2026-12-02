"""Check the finite donor bound or reconstruct its evidence from the public project."""

import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import zipfile


HERE = Path(__file__).resolve().parent
PROJECT = "https://www.openhumans.org/api/public/project/396/"
CATALOG = PROJECT + "datafiles/?limit=2100"
FAMILY = {
    "DEXCOM_G6_G5_NATIVE_XDRIP": "Dexcom",
    "DEXCOM_G6_NATIVE": "Dexcom",
    "LIBRE_1_LIMITTER": "Libre",
    "LIBRE_1_TOMATO": "Libre",
    "UNKNOWN": None,
}


def fingerprint(obj):
    encoded = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def download(url):
    result = subprocess.run(
        ["curl", "-fsSL", "--max-time", "30", "--max-filesize", "32000000", url],
        capture_output=True,
    )
    if result.returncode:
        # A redirected object URL can be signed. Do not echo it.
        raise ValueError(f"Public download failed (curl exit {result.returncode}). Keep the cache and retry when available.")
    return result.stdout


def read_archive(record, cache):
    key = record["metadata"]["md5"].lower()
    stored = cache / (key + ".json")
    if stored.exists():
        return json.loads(stored.read_text())
    data = download(record["download_url"])
    if hashlib.md5(data).hexdigest() != key:
        raise ValueError("The archive does not match the uploader's MD5.")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = [n for n in archive.namelist() if n.split("/")[-1].lower() == "glucosevalues.json"]
        if len(names) != 1:
            raise ValueError("Expected exactly one GlucoseValues.json table.")
        rows = json.loads(archive.read(names[0]))
    sources = set()
    for row in rows:
        t, value, sensor = row.get("timestamp"), row.get("value"), row.get("sourceSensor")
        if (row.get("isValid", True) and isinstance(t, int) and 946684800000 <= t < 2208988800000
                and isinstance(value, (int, float)) and 40 <= value <= 400 and isinstance(sensor, str)):
            sources.add(sensor)
    result = {"sha256": hashlib.sha256(data).hexdigest(), "sources": sorted(sources)}
    staged = stored.with_suffix(".tmp")
    staged.write_text(json.dumps(result))
    staged.replace(stored)
    return result


def reconstruct(page, cache):
    rows = page["results"]
    if (page.get("next") or page.get("previous") or len(rows) != page["count"]
            or len({r["id"] for r in rows}) != page["count"]):
        raise ValueError("Expected a complete, single-page catalog with distinct file IDs.")
    kinds = Counter()
    inventory = []
    donors = defaultdict(dict)
    for record in rows:
        key = record["metadata"]["md5"].lower()
        if record["source_project"] != PROJECT or not re.fullmatch("[0-9a-f]{32}", key):
            raise ValueError("Unexpected project or missing uploader digest.")
        tags = set(record["metadata"]["tags"]) & {"GlucoseValues", "BgReadings"}
        if len(tags) > 1:
            raise ValueError("Mixed-schema file requires manual inspection.")
        kind = next(iter(tags), "other")
        inventory.append([key, kind])
        kinds[kind] += 1
        if kind == "GlucoseValues":
            donors[record["user"]["id"]][key] = record
    if len({k for k, _ in inventory}) != len(rows):
        raise ValueError("The frozen release has one unique archive digest per file.")
    # Cover every donor except the one with the most native files. All unread
    # files of the omitted donor are free to contain any glucose source.
    groups = sorted(donors.values(), key=lambda group: (len(group), sorted(group)))
    if not groups:
        raise ValueError("No native files in the catalog.")
    evidence = []
    for i, group in enumerate(groups):
        item = {"native_archives": len(group), "source_sets": []}
        if i < len(groups) - 1:
            histogram = Counter()
            signatures = []
            for key, record in sorted(group.items()):
                obs = read_archive(record, cache)
                sources = tuple(sorted(set(obs["sources"])))
                if not re.fullmatch("[0-9a-f]{64}", obs["sha256"]) or set(sources) - FAMILY.keys():
                    raise ValueError("Unexpected digest or source label. Review before interpreting the data.")
                histogram[sources] += 1
                signatures.append([key, obs["sha256"], sources])
            item["source_sets"] = [{"labels": list(labels), "archives": count}
                                   for labels, count in sorted(histogram.items())]
            item["archive_and_label_sha256"] = fingerprint(signatures)
        evidence.append(item)
    return {
        "catalog_files": len(rows),
        "file_categories": dict(kinds),
        "catalog_digest_and_category_sha256": fingerprint(sorted(inventory)),
        "native_donor_grouping_sha256": fingerprint(sorted(sorted(group) for group in groups)),
        "native_groups_by_size": evidence,
    }


def bound(evidence):
    groups = evidence["native_groups_by_size"]
    if (sum(evidence["file_categories"].values()) != evidence["catalog_files"]
            or sum(g["native_archives"] for g in groups) != evidence["file_categories"]["GlucoseValues"]):
        raise ValueError("The file totals do not reconcile.")
    checked = excluded = 0
    for g in groups:
        seen = 0
        families = set()
        for row in g["source_sets"]:
            count = row["archives"]
            if not isinstance(count, int) or count <= 0:
                raise ValueError("Archive multiplicity must be positive.")
            seen += count
            families.update(FAMILY[label] for label in row["labels"] if FAMILY[label])
        if seen > g["native_archives"]:
            raise ValueError("More inspected files than listed.")
        checked += seen
        if seen == g["native_archives"] and len(families) <= 1:
            excluded += 1
    return {"archives_required_for_bound": checked, "fully_checked_single_family_donors": excluded,
            "maximum_possible_cross_brand_donors": len(groups) - excluded}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="Reconstruct the certificate from source.")
    parser.add_argument("--catalog", type=Path, help="Complete saved public API envelope for source replay.")
    parser.add_argument("--cache", type=Path, help="Archive digest and eligible label cache for source replay.")
    args = parser.parse_args()
    frozen = json.loads((HERE / "certificate.json").read_text())
    if args.replay:
        if args.cache is None:
            parser.error("--replay requires --cache DIR")
        args.cache.mkdir(parents=True, exist_ok=True)
        page = json.loads(args.catalog.read_text() if args.catalog else download(CATALOG))
        evidence = reconstruct(page, args.cache)
        if evidence != frozen["evidence"]:
            raise SystemExit("Source evidence changed. The historical bound has not been reproduced.")
    else:
        if args.cache or args.catalog:
            parser.error("--cache and --catalog are for --replay")
        evidence = frozen["evidence"]
    result = bound(evidence)
    if result != frozen["bound"]:
        raise SystemExit("Bound differs from the recorded certificate.")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
