"""Replay two complete CT exteriors, one core review and all photo widths from public sources."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image
from source_replay import (
    AGENT,
    INPUT,
    cores,
    photo_width,
    registered_cores,
    resource,
    shape,
)


def read_table(name):
    with (INPUT / name).open(newline="") as f:
        return {int(row["apple"]): row for row in csv.DictReader(f)}


def report(work):
    roster = read_table("roster.csv")
    shapes = read_table("shape.csv")
    selected = {
        group: min(i for i in shapes if roster[i]["class"] == group)
        for group in ("C", "F")
    }
    exteriors = {}
    for group, apple in selected.items():
        data = json.loads((work / f"{apple}-shape/shape.json").read_text())
        reference = shapes[apple]
        differences = {
            k: abs(data[k] - float(reference[k]))
            for k in ("primary", "inner", "outer", "coarse", "transverse")
        }
        count = int(reference["ct_levels"])
        assert (
            len(data["raw_member_sha256"]) == data["published_masks_matched"] == count
        )
        assert max(differences.values()) < 2e-10
        exteriors[group] = {
            "apple": apple,
            "CT_levels": count,
            "masks_matching_source_pixels": data["published_masks_matched"],
            "maximum_ratio_difference": max(differences.values()),
            "original_member_sha256": data["raw_member_sha256"],
        }
    photo_errors = {}
    for i, ref in shapes.items():
        p = json.loads((work / f"{i}-photo/photo-width.json").read_text())
        assert p["apple"] == i and p["photo"] == int(ref["largest_photo"])
        photo_errors[i] = abs(p["transverse_photo"] - float(ref["transverse_photo"]))
    assert max(photo_errors.values()) < 2e-10
    reread = {}
    apple = selected["C"]
    for mode in ("registered", "core"):
        folder = work / f"{apple}-{mode}"
        inputs = json.loads((folder / "member-sha256.json").read_text())
        pixels = {}
        for path in sorted(folder.glob("*.png")):
            with Image.open(path) as im:
                pixels[path.name] = hashlib.sha256(im.tobytes()).hexdigest()
        assert len(pixels) == len(inputs) * (2 if mode == "registered" else 1)
        reread[mode] = {"original_member_sha256": inputs, "core_pixels_sha256": pixels}
    return {
        "first_apple_by_class": selected,
        "exterior_source_check": exteriors,
        "raw_exterior_masks_compared": sum(d["CT_levels"] for d in exteriors.values()),
        "photo_widths_checked": len(photo_errors),
        "maximum_photo_width_difference": max(photo_errors.values()),
        "first_C_core_replay": reread,
    }


def fetch(work, masks, workers):
    roster = read_table("roster.csv")
    sizes = read_table("shape.csv")
    selected = [min(i for i in sizes if roster[i]["class"] == g) for g in ("C", "F")]
    work.mkdir(parents=True, exist_ok=True)
    if masks is None:
        masks = work / "source-photo-masks.zip"
        if not masks.exists():
            src = resource("registration", "segmentation masks.zip")
            with urlopen(
                Request(src["links"]["self"], headers={"User-Agent": AGENT}), timeout=60
            ) as response:
                data = response.read(src["size"] + 1)
            if (
                len(data) != src["size"]
                or "md5:" + hashlib.md5(data).hexdigest() != src["checksum"]
            ):
                raise IOError("Invalid photo mask download")
            masks.write_bytes(data)

    def folder(name):
        path = work / name
        path.mkdir(parents=True, exist_ok=True)
        return path

    for i in selected:
        shape(i, folder(f"{i}-shape"), workers)
    first = selected[0]
    registered_cores(first, folder(f"{first}-registered"), workers)
    cores(first, folder(f"{first}-core"), workers)
    for i in sorted(sizes):
        photo_width(i, folder(f"{i}-photo"), masks)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument(
        "--existing",
        action="store_true",
        help="Check a completed set of source replay outputs",
    )
    p.add_argument("--photo-masks", type=Path)
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    if not args.existing:
        fetch(args.work, args.photo_masks, args.workers)
    args.output.write_text(
        json.dumps(
            report(args.work),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    )
