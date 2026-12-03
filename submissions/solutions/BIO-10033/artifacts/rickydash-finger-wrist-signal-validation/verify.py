"""Independently compare complete MAT streams, decode numeric records and recover the paper's tables."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from math import dist, fsum, prod
import mmap
from pathlib import Path
from statistics import correlation
from struct import unpack_from
from tempfile import TemporaryFile
from xml.etree import ElementTree as ET
import zlib

import numpy as np

from inputs import sources


def element(buf, start):
    """Return a MATLAB level-5 data element, honoring small elements and 8-byte padding."""
    word, size = unpack_from("<II", buf, start)
    small_size = word >> 16
    if small_size:
        if small_size > 4:
            raise ValueError("Malformed small element")
        return word & 0xffff, buf[start+4:start+4+small_size], start + 8
    end = start + 8 + size
    if end > len(buf):
        raise ValueError("Truncated element")
    return word, buf[start+8:end], start + 8 + 8*((size+7)//8)


def array_info(buf, start=0):
    _, flags, pos = element(buf, start)
    _, dim_bytes, pos = element(buf, pos)
    _, name, pos = element(buf, pos)
    dims = tuple(int(x) for x in np.frombuffer(dim_bytes, dtype="<i4"))
    return bytes(flags), dims, bytes(name).decode("ascii"), pos


def copy_field_data(path, consume):
    """Stream every decompressed byte after the root variable's name to the consumer."""
    total = 0
    body_hash = sha256()
    with path.open("rb") as f:
        header = f.read(136)
        kind, encoded_size = unpack_from("<II", header, 128)
        if header[126:128] != b"IM" or kind != 15 or encoded_size != path.stat().st_size - 136:
            raise ValueError("Expected one little-endian compressed matrix")
        inflater = zlib.decompressobj()
        first = inflater.decompress(f.read(2**18))
        matrix, body_size = unpack_from("<II", first)
        flags, dims, name, start = array_info(first, 8)
        if matrix != 14 or flags[0] != 2 or name != path.stem:
            raise ValueError("Unexpected top-level MATLAB struct")
        chunk = first[start:]
        while True:
            body_hash.update(chunk)
            consume(chunk)
            total += len(chunk)
            block = f.read(2**20)
            if not block:
                break
            chunk = inflater.decompress(block)
        if not inflater.eof or inflater.unused_data or total + start != body_size + 8:
            raise ValueError("Incomplete or trailing compressed data")
    return flags, dims, total, body_hash.hexdigest()


TYPES = {1: "i1", 2: "u1", 3: "<i2", 4: "<u2", 5: "<i4", 6: "<u4",
         7: "<f4", 9: "<f8", 12: "<i8", 13: "<u8"}


def struct_rows(buf, dims):
    _, slot, pos = element(buf, 0)
    width = unpack_from("<i", slot)[0]
    _, field_bytes, pos = element(buf, pos)
    names = [bytes(field_bytes[i:i+width]).rstrip(b"\x00").decode("ascii")
             for i in range(0, len(field_bytes), width)]
    for _ in range(prod(dims)):
        row = {}
        for name in names:
            kind, matrix, pos = element(buf, pos)
            if kind != 14:
                raise ValueError("Expected MATLAB array")
            flags, shape, _, data_start = array_info(matrix)
            kind, raw, end = element(matrix, data_start)
            if end != len(matrix):
                raise ValueError("Unexpected extra data in struct field")
            if flags[0] == 4:
                if kind != 16:
                    raise ValueError("Expected UTF-8 task label")
                value = bytes(raw).decode("utf-8")
            else:
                value = np.frombuffer(raw, dtype=TYPES[kind])
                if value.size != prod(shape):
                    raise ValueError("Array size disagrees with declared dimensions")
            row[name] = (shape, value)
        yield row
    if pos != len(buf):
        raise ValueError("Bytes remain after the final struct record")


def interpret_free(buf, dims):
    lengths, scores = [], []
    ids = set()
    missing = 0
    for row in struct_rows(buf, dims):
        if set(row) != {"Subject_ID", "acc_x", "acc_y", "acc_z", "acc_mag", "waterloo", "fazio"}:
            raise ValueError("Unexpected free-living fields")
        person = int(row["Subject_ID"][1].item())
        if person in ids:
            raise ValueError("Duplicate ID")
        ids.add(person)
        fields = [row[key] for key in ("acc_x", "acc_y", "acc_z", "acc_mag")]
        n = fields[0][1].size
        if any(shape != (n, 1) for shape, values in fields):
            raise ValueError("Unexpected dimensions in free-living record")
        missing += sum(int(np.count_nonzero(~np.isfinite(values))) for _, values in fields)
        lengths.append(n)
        scores.append((float(row["waterloo"][1].item()), float(row["fazio"][1].item())))
    w, f = zip(*scores)
    return {
        "participants": len(ids), "sample_rows_per_field": sum(lengths),
        "acceleration_values_compared_per_file": 4*sum(lengths),
        "nonfinite_acceleration_values_per_file": missing,
        "sample_rows_per_record_range": [min(lengths), max(lengths)],
        "waterloo_range": [min(w), max(w)], "fazio_range": [min(f), max(f)],
        "paired_questionnaire_r": round(correlation(w, f), 9),
    }


def compare_archives(paths):
    with TemporaryFile() as spool:
        finger = copy_field_data(paths["freeLivingFingerData.mat"], spool.write)
        spool.seek(0)
        def compare(block):
            if spool.read(len(block)) != block:
                raise ValueError("Free-living field data differ byte for byte")
        wrist = copy_field_data(paths["freeLivingWristData.mat"], compare)
        if spool.read(1) or wrist != finger:
            raise ValueError("Free-living dimensions, array flags or body lengths differ")
        with mmap.mmap(spool.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
            values = interpret_free(memoryview(mapped), finger[1])
    return {"root_dimensions": list(finger[1]), "matched_decompressed_bytes": finger[2],
            "field_data_sha256": finger[3], "compared_byte_by_byte": True, "numeric_summary": values}


def task_score(row, site, trim):
    distance = []
    for side in ("Right", "Left"):
        axes = [row[f"{site}_{side}_{a}"][1] for a in "xyz"]
        if trim:
            axes = [axis[trim:-trim] for axis in axes]
        if not all(np.isfinite(axis).all() for axis in axes) or len(axes[0]) < 2:
            return None
        before = zip(*(axis[:-1] for axis in axes))
        after = zip(*(axis[1:] for axis in axes))
        distance.append(fsum(dist(a, b) for a, b in zip(before, after)))
    return abs(distance[0] - distance[1])/sum(distance) if sum(distance) else None


def check_lab(path, trim=0):
    tasks = ("flipping-pages", "buttoning", "tying-shoes")
    sites = ("Finger", "Wrist")
    by_person = defaultdict(lambda: defaultdict(list))
    task_counts = Counter()
    different_trials = equal_vectors = total = skipped = 0
    hand_matches = {site: {"axis_pairs": 0, "trials_all_three_axes": 0} for site in sites}
    # The independent reader handles both the numeric storage type and matrix
    # dimensions; the laboratory file is small enough to decompress in memory.
    with TemporaryFile() as tmp:
        _, dims, _, _ = copy_field_data(path, tmp.write)
        tmp.seek(0)
        data = memoryview(tmp.read())
    for row in struct_rows(data, dims):
        total += 1
        for site in sites:
            n_equal = 0
            for a in "xyz":
                left, right = (row[f"{site}_{hand}_{a}"] for hand in ("Left", "Right"))
                n_equal += int(left[0] == right[0] and np.array_equal(left[1], right[1], equal_nan=True))
            hand_matches[site]["axis_pairs"] += n_equal
            hand_matches[site]["trials_all_three_axes"] += int(n_equal == 3)
        equal = sum(np.array_equal(row[f"Finger_{h}_{a}"][1], row[f"Wrist_{h}_{a}"][1], equal_nan=True)
                    for h in ("Right", "Left") for a in "xyz")
        different_trials += int(equal < 6)
        equal_vectors += equal
        label = row["Task_Name"][1].removeprefix("-")
        if label not in tasks:
            continue
        pair = tuple(task_score(row, site, trim) for site in sites)
        if None in pair:
            skipped += 1
            continue
        person = int(row["Subject_ID"][1].item())
        by_person[person][label].append(pair)
        task_counts[label] += 1
    person_scores = []
    for person in sorted(by_person):
        groups = by_person[person]
        if not all(groups[label] for label in tasks):
            continue
        pair = []
        for site in range(2):
            probabilities = []
            for label in tasks[1:]:
                outcomes = [int(a[site] > b[site]) + 0.5*int(a[site] == b[site])
                            for a in groups[tasks[0]] for b in groups[label]]
                probabilities.append(fsum(outcomes)/len(outcomes))
            pair.append(fsum(probabilities)/len(probabilities))
        person_scores.append(pair)
    finger, wrist = zip(*person_scores)
    delta = [a-b for a, b in person_scores]
    n = len(delta)
    index = np.random.default_rng(33043).integers(n, size=(20000, n))
    boot = [fsum(np.bincount(draw, minlength=n)*delta)/n for draw in index]
    limits = [round(float(q), 9) for q in np.percentile(boot, [2.5, 97.5])]
    finger_boot = [fsum(finger[i] for i in draw)/n for draw in index]
    finger_limits = [round(float(q), 9) for q in np.percentile(finger_boot, [2.5, 97.5])]
    return {
        "all_trials_in_archive": total, "site_axis_pairs_examined": total*6,
        "same_site_axis_vectors": equal_vectors, "trials_with_at_least_one_different_site_axis": different_trials,
        "identical_left_right_channels": hand_matches,
        "task_counts_with_both_site_scores": dict(sorted(task_counts.items())),
        "target_trials_excluded_missing_or_degenerate": skipped,
        "participants_in_paired_task_analysis": n,
        "finger_task_rank_probability": round(fsum(finger)/n, 9),
        "finger_task_rank_bootstrap_95_percentile": finger_limits,
        "wrist_task_rank_probability": round(fsum(wrist)/n, 9),
        "finger_minus_wrist": round(fsum(delta)/n, 9),
        "paired_bootstrap_95_percentile": limits,
        "participants_finger_higher_equal_lower": [sum(x>0 for x in delta), sum(x==0 for x in delta), sum(x<0 for x in delta)],
    }


def paper_tables(path):
    tree = ET.parse(path)
    protocol = next(t for t in tree.iter("table-wrap") if t.findtext("label") == "Table 1")
    labels = {}
    for tr in protocol.iter("tr"):
        cells = [" ".join("".join(c.itertext()).split()) for c in tr]
        if len(cells) == 3:
            labels[cells[1]] = cells[2]
    task_labels = {name: labels[name] for name in ("Flipping pages of a magazine", "Buttoning a shirt", "Tying shoelaces")}
    if list(task_labels.values()) != ["Unilateral", "Bilateral", "Bilateral"]:
        raise ValueError("Laboratory task interpretation disagrees with the paper")
    table = next(t for t in tree.iter("table-wrap") if t.findtext("label") == "Table 4")
    rows = [[" ".join("".join(cell.itertext()).split()) for cell in tr] for tr in table.iter("tr")]
    where = next(i for i, row in enumerate(rows) if row[0].startswith("Proposed measure M"))
    wrist, finger = rows[where][-3:], rows[where+1][-3:]
    if (wrist[0], finger[0]) != ("Wrist", "Finger"):
        raise ValueError("Table labels changed")
    parsed = {site: [Decimal(x.rstrip("*")) for x in values] for site, *values in (finger, wrist)}
    delta = [a-b for a, b in zip(parsed["Finger"], parsed["Wrist"])]
    return {"finger_waterloo_fazio": list(map(float, parsed["Finger"])),
            "wrist_waterloo_fazio": list(map(float, parsed["Wrist"])),
            "finger_minus_wrist": dict(zip(("waterloo", "fazio"), map(float, delta))),
            "table_1_protocol_labels": task_labels}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=Path("source-cache"))
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = sources(args.source_dir)
    main = json.loads(args.result.read_bytes())
    archive = compare_archives(paths)
    for key, value in archive["numeric_summary"].items():
        if main["free_living"][key] != value:
            raise ValueError(f"Free-living summary differs for {key}")
    lab = check_lab(paths["inLaboratoryData.mat"])
    if lab != main["laboratory"]:
        raise ValueError("Laboratory task results differ between implementations")
    sensitivity = {}
    for trim in (67, 134):
        result = check_lab(paths["inLaboratoryData.mat"], trim)
        fields = ("participants_in_paired_task_analysis", "task_counts_with_both_site_scores",
                  "finger_task_rank_probability", "wrist_task_rank_probability", "finger_minus_wrist")
        sensitivity[str(trim)] = {field: result[field] for field in fields}
    if sensitivity != main["synchronization_sensitivity"]:
        raise ValueError("Laboratory timing sensitivities differ")
    paper = paper_tables(paths["lee-2019.xml"])
    if paper["finger_minus_wrist"] != main["free_living"]["published_finger_minus_wrist_r"]:
        raise ValueError("Reported location differences disagree with the source article")
    output = {"archive": archive, "laboratory": lab, "synchronization_sensitivity": sensitivity, "published_tables": paper,
              "all_primary_counts_and_effects_verified": True}
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
