"""Apply the published Windmill cutoff to the plotted more-affected-hand measurements."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from PIL import Image

from bounds import GROUPS, both_cohorts, moment_enclosure, value_bands, witnessed_counts

HERE = Path(__file__).resolve().parent


def source_bytes(source, path):
    if path is None:
        request = Request(
            source["url"], headers={"User-Agent": "MirrorGripValidation/1.0"}
        )
        with urlopen(request, timeout=45) as f:
            data = f.read(source["bytes"] + 1)
    else:
        data = path.read_bytes()
    if len(data) != source["bytes"] or sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("Source size or SHA-256 differs from the versioned record")
    return data


def table_rows(table):
    rows = []
    for tr in table.findall(".//tr"):
        cells = [
            " ".join("".join(c.itertext()).split()) for c in tr if c.tag in {"td", "th"}
        ]
        if cells:
            rows.append(cells)
    return rows


def study_groups(xml):
    root = ET.fromstring(xml)
    tables = {t.findtext("label"): table_rows(t) for t in root.findall(".//table-wrap")}
    if not {"Table 1", "Table 3"} <= tables.keys():
        raise ValueError("Missing article tables")
    if not all(
        city in v for city, v in zip(("Leuven", "Melbourne"), tables["Table 1"][0][2:4])
    ):
        raise ValueError("Unexpected recruitment-site columns")
    site_rows = tables["Table 1"]
    moment_rows = tables["Table 3"]
    site_start = next(i for i, row in enumerate(site_rows) if row[0] == "CST wiring")
    moment_start = next(
        i for i, row in enumerate(moment_rows) if row[0] == "CST wiring pattern"
    )
    site_rows = site_rows[site_start + 1 : site_start + 4]
    moment_rows = moment_rows[moment_start + 1 : moment_start + 4]
    groups = []
    for label in GROUPS:
        (site_row,) = [row for row in site_rows if row[0].lower() == label]
        (moment_row,) = [row for row in moment_rows if row[0].lower() == label]
        leuven, melbourne, total = [int(site_row[i].split()[0]) for i in (2, 3, 5)]
        match = re.fullmatch(r"(\d+\.\d+)\s*\((\d+\.\d+)\)", moment_row[1])
        if not match or leuven + melbourne != total:
            raise ValueError("Unexpected TMS group counts or descriptive moments")
        groups.append(
            dict(
                leuven=leuven,
                melbourne=melbourne,
                total=total,
                mean=float(match[1]),
                sd=float(match[2]),
            )
        )
    return groups


def nonempty_runs(positions):
    if not len(positions):
        return []
    splits = np.flatnonzero(np.diff(positions) > 1) + 1
    return [(int(part[0]), int(part[-1])) for part in np.split(positions, splits)]


def extract_geometry(docx, source):
    with ZipFile(BytesIO(docx)) as archive:
        doc = ET.fromstring(archive.read("word/document.xml"))
        paragraphs = doc.findall(".//{*}p")
        labels = [
            "".join(t.text or "" for t in p.iterfind(".//{*}t")) for p in paragraphs
        ]
        (index,) = [i for i, text in enumerate(labels) if text.startswith("Figure S1.")]
        assert (
            "more-affected (left panel)" in labels[index]
            and "wiring pattern" in labels[index]
        )
        (blip,) = paragraphs[index - 1].findall(".//{*}blip")
        rid = blip.get(
            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
        )
        rels = ET.fromstring(archive.read("word/_rels/document.xml.rels"))
        (relation,) = [r for r in rels if r.get("Id") == rid]
        member = "word/" + relation.get("Target")
        assert member == source["member"]
        image_data = archive.read(member)
    if sha256(image_data).hexdigest() != source["member_sha256"]:
        raise ValueError("Unexpected source figure")
    image = Image.open(BytesIO(image_data)).convert("L")
    assert image.size == (1439, 2078)
    raster = np.asarray(image)

    # The five printed tick labels, from 1.00 at the top to 0.00 at the bottom.
    tick_rows = np.flatnonzero((raster[320:760, 123:166] < 130).any(axis=1)) + 320
    ticks = nonempty_runs(tick_rows)
    assert len(ticks) == 5
    centers = np.array([(a + b) / 2 for a, b in ticks])
    values = np.array([1.0, 0.75, 0.5, 0.25, 0.0])
    slope, intercept = np.polyfit(values, centers, 1)
    residual = float(np.max(np.abs(centers - (intercept + slope * values))))
    assert residual < 0.5 and slope < 0

    # Only the data area of S1A. It contains the three vertical columns of round markers.
    occupied = np.flatnonzero((raster[300:788, 210:640] < 185).any(axis=0)) + 210
    columns = nonempty_runs(occupied)
    assert len(columns) == 3
    by_group = []
    for left, right in columns:
        ys = np.flatnonzero((raster[300:788, left : right + 1] < 185).any(axis=1)) + 300
        by_group.append(nonempty_runs(ys))
    return (
        by_group,
        float(intercept),
        float(slope),
        {
            "tick_label_center_rows": centers.tolist(),
            "row_at_zero": float(intercept),
            "pixels_per_unit": float(-slope),
            "max_tick_center_residual_pixels": residual,
            "column_widths_pixels": [b - a + 1 for a, b in columns],
            "ink_components_per_column": [len(runs) for runs in by_group],
        },
    )


def calculate(docx, xml, source):
    groups = study_groups(xml)
    runs, intercept, slope, geometry = extract_geometry(docx, source)
    scenarios = {}
    schemes = [
        ("primary", 0.30, 12, 2),
        ("cutoff_0_28", 0.28, 12, 2),
        ("cutoff_0_32", 0.32, 12, 2),
        ("larger_glyph_and_guard", 0.30, 14, 6),
        ("one_per_separate_component", 0.30, None, 2),
    ]
    for name, cutoff, height, guard in schemes:
        bands = [value_bands(r, intercept, slope, height, guard) for r in runs]
        bounds = [
            witnessed_counts(b, g["total"], cutoff) for b, g in zip(bands, groups)
        ]
        scenarios[name] = {
            "cutoff": cutoff,
            "max_single_marker_rows": height,
            "axis_guard_pixels": guard,
            **both_cohorts(bounds, groups, intervals=name == "primary"),
        }
    bands = [value_bands(r, intercept, slope, 12, 2) for r in runs]
    extra = [moment_enclosure(b, g, 0.30) for b, g in zip(bands, groups)]
    return {
        "group_denominators_and_reported_moments": dict(zip(GROUPS, groups)),
        "geometry": geometry,
        "screening_results": scenarios,
        "all_plotted_with_moment_constraints": {
            "integer_allocations_passing_necessary_checks": dict(
                zip(GROUPS, (x[1] for x in extra))
            ),
            **both_cohorts([x[0] for x in extra], groups),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--supplement", type=Path, help="Optional pinned publisher DOCX"
    )
    parser.add_argument("--article", type=Path, help="Optional pinned PMC JATS XML")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    src = json.loads((HERE / "sources.json").read_text())
    docx = source_bytes(src["supplement"], args.supplement)
    xml = source_bytes(src["tables"], args.article)
    result = calculate(docx, xml, src["supplement"])
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
