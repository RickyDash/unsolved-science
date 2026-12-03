"""Recompute the aggregates with XML, decimal arithmetic and automatic heater detection."""
import argparse
from decimal import Decimal
from io import BytesIO
import json
from pathlib import Path
from posixpath import join, normpath
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from inputs import workbook_bytes


NS = {"w": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
ZERO = Decimal(0)
TENTH = Decimal("0.1")


def read_xml(data):
    records = {}
    with ZipFile(BytesIO(data)) as archive:
        sheets = ET.fromstring(archive.read("xl/workbook.xml")).findall("w:sheets/w:sheet", NS)
        rel = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {r.attrib["Id"]: r.attrib["Target"] for r in rel}
        for sheet in sheets:
            name = sheet.attrib["name"]
            if name not in ("Fig. 7d", "Fig. 7e"):
                continue
            path = targets[sheet.attrib[R_ID]]
            path = path.lstrip("/") if path.startswith("/") else normpath(join("xl", path))
            tree = ET.fromstring(archive.read(path))
            trace = {}
            for row in tree.findall("w:sheetData/w:row", NS)[1:]:
                cells = {}
                for cell in row.findall("w:c", NS):
                    column = cell.attrib["r"].rstrip("0123456789")
                    if column in ("A", "C", "D", "E"):
                        value = cell.findtext("w:v", namespaces=NS)
                        if value is None:
                            raise ValueError(f"Missing numeric cell in {name}")
                        # The released channels have far coarser resolution. Remove
                        # serialized floating-point tails before inclusive cutoffs.
                        cells[column] = Decimal(value).quantize(Decimal("0.000000001"))
                t = int(cells["A"])
                if cells["A"] != t or t in trace:
                    raise ValueError(f"Non-integer or duplicate timestamp in {name}")
                trace[t] = (cells["C"], cells["D"], cells["E"])
            if sorted(trace) != list(range(1, len(trace) + 1)):
                raise ValueError(f"Time support in {name} is not consecutive")
            records[name] = trace
    if set(records) != {"Fig. 7d", "Fig. 7e"}:
        raise ValueError("Expected both surgical records")
    return records


def detect(trace):
    # A 0.2 °C rise within 10 s marks an abrupt heating event in the bottom sensor.
    # Group contiguous detections (allow 60 s gaps), then take the first local
    # maximum through 45 s after the final crossing. No figure coordinates needed.
    groups = []
    for t in range(11, len(trace) + 1):
        if trace[t][0] - trace[t - 10][0] > Decimal("0.2"):
            if not groups or t - groups[-1][-1] > 60:
                groups.append([])
            groups[-1].append(t)
    return [max(range(g[0], min(len(trace), g[-1] + 45) + 1), key=lambda t: trace[t][0])
            for g in groups]


def compare(trace, peaks, start, lead, recovery, primary):
    times = set(range(start + 1, len(trace) + 1))
    excluded = set().union(*(range(t - lead, t + recovery) for t in peaks))
    usable = times - excluded
    errors = {t: trace[t][1] - trace[t][2] for t in times}
    abs_error = {t: abs(v) for t, v in errors.items()}
    limits = [Decimal("0.05"), TENTH, Decimal("0.15")]
    counts = [sum(abs_error[t] <= cutoff for t in usable) for cutoff in limits]
    good_all = sum(v <= TENTH for v in abs_error.values())
    low_device = {t for t in usable if trace[t][1] < 36}
    low_reference = {t for t in usable if trace[t][2] < 36}
    cells = {
        "both_below": len(low_device & low_reference),
        "device_only_below": len(low_device - low_reference),
        "reference_only_below": len(low_reference - low_device),
        "neither_below": len(usable - (low_device | low_reference)),
    }
    count = len(usable)
    data = {
        "start_exclusive_s": start,
        "lead_s": lead,
        "recovery_s": recovery,
        "post_start_s": len(times),
        "excluded_after_start_s": len(times & excluded),
        "retained_s": count,
        "within_0_05_s": counts[0],
        "within_0_1_s": counts[1],
        "within_0_15_s": counts[2],
        "below_36_c_seconds": cells,
        "post_start_within_0_1_s_before_heater_exclusions": good_all,
    }
    means = {
        "retained_fraction_of_full_trace": count / len(trace),
        "within_0_1_fraction": counts[1] / count,
        "mean_device_minus_reference_c": float(sum((errors[t] for t in usable), ZERO) / count),
        "mae_c": float(sum((abs_error[t] for t in usable), ZERO) / count),
        "maximum_within_0_1_fraction_at_same_retained_time": min(1.0, good_all / count),
    }
    for name, value in data.items():
        if primary[name] != value:
            raise ValueError(f"{name} disagrees: XML {value}, main {primary[name]}")
    for name, value in means.items():
        if abs(primary[name] - value) > 1e-9:
            raise ValueError(f"{name} differs from independent result")
    return {
        "paired_seconds_retained": count,
        "within_band_seconds": counts[1],
        "within_band_percent": round(100 * means["within_0_1_fraction"], 6),
        "best_possible_percent_at_same_coverage": round(100 * means["maximum_within_0_1_fraction_at_same_retained_time"], 6),
        "device_only_below_36_s": len(low_device - low_reference),
        "reference_only_below_36_s": len(low_reference - low_device),
    }


def verify(data, primary):
    output = {}
    for name, trace in read_xml(data).items():
        published = primary["records"][name]
        peaks = detect(trace)
        if peaks != published["lower_sensor_peak_s"] or len(trace) != published["paired_s"]:
            raise ValueError(f"Independent heater or time-support mismatch for {name}")
        ref_range = [float(f(row[2] for row in trace.values())) for f in (min, max)]
        if ref_range != published["esophageal_range_c"]:
            raise ValueError(f"Independent reference range mismatch for {name}")
        cutoffs = {"primary": (532, 120, 270), "after_30_min": (1800, 120, 270),
                   "after_60_min": (3600, 120, 270), "last_60_min": (len(trace)-3600, 120, 270),
                   "double_heater_margins": (532, 240, 540)}
        results = {label: compare(trace, peaks, *spec, published["windows"][label])
                   for label, spec in cutoffs.items()}
        # Recover intact runs from the union of disallowed timestamps. Evaluate
        # fixed-length slices at each possible endpoint using exact decimal ranges.
        blocked = set(range(1, 533)).union(*(range(p-120, p+270) for p in peaks))
        levels = [Decimal("0.05"), Decimal("0.10"), Decimal("0.20")]
        plateaus = {str(level): {"endpoints_s": 0, "within_0_1_s": 0} for level in levels}
        run = []
        for t in range(1, len(trace) + 1):
            if t in blocked:
                run.clear()
                continue
            run.append(trace[t][1])
            if len(run) >= 300:
                recent = run[-300:]
                span = max(recent) - min(recent)
                for level in levels:
                    if span <= level:
                        plateaus[str(level)]["endpoints_s"] += 1
                        plateaus[str(level)]["within_0_1_s"] += int(abs(trace[t][1] - trace[t][2]) <= TENTH)
        if plateaus != published["exploratory_device_plateaus"]:
            raise ValueError(f"Device plateau analysis differs for {name}")
        output[name] = {"automatically_detected_peak_s": peaks, "windows": results,
                        "exploratory_device_plateaus": plateaus}
    return {"records": output, "all_counts_and_means_matched": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--result", type=Path, required=True, help="Primary output to check")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main_result = json.loads(args.result.read_bytes())
    result = verify(workbook_bytes(args.source), main_result)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
