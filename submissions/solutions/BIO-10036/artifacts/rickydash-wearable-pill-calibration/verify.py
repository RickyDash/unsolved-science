"""Check the published statistics from the spreadsheet XML and direct person-level refits."""

import argparse
from decimal import Decimal
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import posixpath
import random
from statistics import fmean
import string
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
TIMES = (0, 20, 40, 60, 80, 100, 120)
HERE = Path(__file__).resolve().parent


def read_cells(data):
    with ZipFile(BytesIO(data)) as archive:
        sheets = ET.fromstring(archive.read("xl/workbook.xml")).iter(NS + "sheet")
        sheet, = [s for s in sheets if s.get("name") == "Temp resting and exercise"]
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        target, = [r.get("Target") for r in rels if r.get("Id") == sheet.get(REL)]
        path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            strings = ["".join(si.itertext()) for si in shared.findall(NS + "si")]
        cells = {}
        for cell in ET.fromstring(archive.read(path)).iter(NS + "c"):
            address = cell.get("r")
            raw = cell.findtext(NS + "v")
            if cell.get("t") == "s":
                cells[address] = strings[int(raw)]
            elif cell.get("t") == "inlineStr":
                cells[address] = "".join(cell.find(NS + "is").itertext())
            elif raw is not None:
                cells[address] = Decimal(raw)
        return cells


def decode(data):
    c = read_cells(data)
    assert (c["B1"], c["A3"], c["B2"], c["O2"]) == ("Sitting Period", "Time (min)", "GI pill", "CORE")
    assert c["B3"] == c["O3"] == "Participants"
    left = {c[col + "4"]: col for col in string.ascii_uppercase[1:13]}
    right = {c[col + "4"]: col for col in string.ascii_uppercase[14:26]}
    assert set(left) == set(right) == set(range(1, 13))
    people = []
    for person in sorted(left):
        records = []
        for row, minute in enumerate(TIMES, 5):
            assert c[f"A{row}"] == minute
            pill = c.get(left[person] + str(row))
            core = c.get(right[person] + str(row))
            records.append(None if pill is None or core is None else float(core - pill))
        people.append(records)
    return people


def metrics(errors):
    return {
        "people": len(errors),
        "mean_signed_error_c": fmean(errors),
        "mae_c": fmean(abs(v) for v in errors),
        "rmse_c": math.sqrt(fmean(v * v for v in errors)),
        "within_0_25_c": sum(abs(v) <= 0.250000001 for v in errors),
    }


def endpoint_contrasts(records, sample, external):
    personal_gains, external_gains = [], []
    for i in sample:
        initial, final = records[i][0], records[i][-1]
        if initial is None or final is None:
            continue
        peers = [records[j][0] for j in sample if j != i and records[j][0] is not None]
        if peers:
            peer_error = abs(final - fmean(peers))
            personal_gains.append(peer_error - abs(final - initial))
        external_gains.append(abs(final) - abs(final - external))
    personal = fmean(personal_gains) if personal_gains else None
    transfer = fmean(external_gains) if external_gains else None
    return personal, transfer


def intervals(values):
    ordered = sorted(values)
    def at(fraction):
        pos = fraction * (len(values) - 1)
        left, right = math.floor(pos), math.ceil(pos)
        return ordered[left] + (pos - left) * (ordered[right] - ordered[left])
    return [at(0.025), at(0.975)]


def evaluate(records, external):
    n = len(records)
    ids = list(range(n))
    endpoints = {k: [] for k in ("raw", "other_people_pre_drink", "own_pre_drink", "external_active_period")}
    across = {k: [] for k in endpoints}
    visit_count = 0
    for i, series in enumerate(records):
        others = [records[j][0] for j in ids if j != i and records[j][0] is not None]
        if series[0] is None or not others:
            continue
        offsets = (0.0, fmean(others), series[0], external)
        later = [v for v in series[1:] if v is not None]
        visit_count += len(later)
        for name, offset in zip(endpoints, offsets):
            if series[-1] is not None:
                endpoints[name].append(series[-1] - offset)
            if later:
                across[name].append(fmean(abs(v - offset) for v in later))

    rng = random.Random(10036)
    draws = [[], []]
    for _ in range(20_000):
        selected = [rng.randrange(n) for _ in ids]
        for result, acc in zip(endpoint_contrasts(records, selected, external), draws):
            if result is not None:
                acc.append(result)
    deletions = [endpoint_contrasts(records, [i for i in ids if i != held], external) for held in ids]
    point = endpoint_contrasts(records, ids, external)
    contrasts = {}
    for k, name in enumerate(("peer_mae_minus_personal_mae_c", "raw_mae_minus_external_mae_c")):
        deleted = [r[k] for r in deletions if r[k] is not None]
        contrasts[name] = {
            "estimate": point[k], "refitted_percentile_95": intervals(draws[k]),
            "draws_used": len(draws[k]), "draws_undefined": 20_000 - len(draws[k]),
            "participant_deletion_range": [min(deleted), max(deleted)],
        }
    starts = [series[0] for series in records if series[0] is not None]
    plain = endpoints["raw"]
    return {
        "participants_in_workbook": n,
        "paired_people_by_seated_minute": {str(t): sum(s[k] is not None for s in records) for k, t in enumerate(TIMES)},
        "pre_drink_mean_wearable_minus_pill_c": fmean(starts),
        "pre_drink_individual_offset_range_c": [min(starts), max(starts)],
        "held_out_seated_minute": 120,
        "external_offset_c": external,
        "endpoint": {name: metrics(vals) for name, vals in endpoints.items()},
        "mae_contrasts": contrasts,
        "transfer_gain_at_rounding_endpoints_c": {
            f"{shift:.3f}": fmean(abs(v) - abs(v - shift) for v in plain)
            for shift in (external - 0.005, external + 0.005)
        },
        "post_baseline": {
            "people": len(across["raw"]), "paired_visits": visit_count,
            "participant_balanced_mae_c": {name: fmean(vals) for name, vals in across.items()},
        },
    }


def verify_tree(actual, expected, path="result"):
    if isinstance(expected, dict):
        assert actual.keys() == expected.keys(), path
        return sum(verify_tree(actual[k], v, path + "/" + k) for k, v in expected.items())
    if isinstance(expected, list):
        assert len(actual) == len(expected), path
        return sum(verify_tree(x, y, path) for x, y in zip(actual, expected))
    if isinstance(expected, int):
        assert actual == expected, path
    else:
        assert math.isclose(actual, expected, rel_tol=0, abs_tol=1e-10), path
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.workbook is None:
        with urlopen("https://api.figshare.com/v2/file/download/39663052", timeout=45) as f:
            raw = f.read(35218)
    else:
        raw = args.workbook.read_bytes()
    assert len(raw) == 35217 and hashlib.md5(raw).hexdigest() == "2fab34cd4eb25d8c6044e19f8ef0680a"
    # The midpoint of the separately printed active-period agreement limits is +0.11.
    external = float((Decimal("-0.74") + Decimal("0.96")) / 2)
    reconstructed = evaluate(decode(raw), external)
    checked = verify_tree(reconstructed, json.loads(args.result.read_text()))
    output = {
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "aggregate_numeric_fields_checked": checked,
        "absolute_tolerance": 1e-10,
        "participant_resamples_checked": 20_000,
        "contrasts_checked_per_resample": 2,
        "method": "Spreadsheet XML and decimal cell differences, direct per-person refits, sorted percentile interpolation. The random draws use the same specified Python generator and seed.",
    }
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
