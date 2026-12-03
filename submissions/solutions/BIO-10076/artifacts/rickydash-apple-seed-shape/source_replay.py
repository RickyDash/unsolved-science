"""Re-read one fruit from the pinned Zenodo releases using verified ZIP members."""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import time
from urllib.request import Request, urlopen
import zipfile
import zlib

import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage

from exterior import geometry, mask_from_tiff
from replicate_shape import caliper

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "input"
AGENT = "Kanzi-ecology-archive-replay/1.0"


def resource(record, name):
    meta = json.loads((INPUT / (record + "-record.json")).read_text())
    return next(f for f in meta["files"] if f["key"] == name)


def get_range(file, start, end):
    total = file["size"]
    url = file["links"]["self"] + f"?range_start={start}&range_end={end}"
    headers = {
        "Range": f"bytes={start}-{end}",
        "Accept-Encoding": "identity",
        "User-Agent": AGENT,
    }
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=45) as resp:
                if (
                    resp.status != 206
                    or resp.headers.get("Content-Range")
                    != f"bytes {start}-{end}/{total}"
                ):
                    raise IOError("Unmatched byte range for versioned source file")
                data = resp.read(end - start + 2)
            if len(data) != end - start + 1:
                raise IOError("Incomplete ZIP range")
            return data
        except OSError:
            if attempt == 2:
                raise
            time.sleep(1 + 2 * attempt)


class DirectoryReader(io.RawIOBase):
    """Seekable central-directory reader that avoids copying whole CT volumes."""

    def __init__(self, file):
        self.file = file
        self.size = file["size"]
        self.pos = 0

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = max(0, [offset, self.pos + offset, self.size + offset][whence])
        return self.pos

    @lru_cache(maxsize=4)
    def block(self, start, end):
        return get_range(self.file, start, end)

    def read(self, size=-1):
        if self.pos >= self.size or size == 0:
            return b""
        n = self.size - self.pos if size < 0 else min(size, self.size - self.pos)
        start = self.pos
        self.pos += n
        if n >= 262144:
            return self.block(start, self.pos - 1)
        low = (start // 262144) * 262144
        end = min(self.size - 1, max(low + 262143, self.pos - 1))
        return self.block(low, end)[start - low : self.pos - low]


def members_for(file, apple):
    with zipfile.ZipFile(DirectoryReader(file)) as source:
        return [
            row
            for row in source.infolist()
            if not row.is_dir() and Path(row.filename).parent.name == str(apple)
        ]


def read_member(file, entry):
    start = entry.header_offset
    raw = get_range(
        file, start, min(file["size"] - 1, start + entry.compress_size + 200)
    )
    if raw[:4] != b"PK\x03\x04":
        raise IOError("Invalid local ZIP header")
    n, extra = struct.unpack_from("<HH", raw, 26)
    offset = 30 + n + extra
    if raw[30 : 30 + n].decode() != entry.filename:
        raise IOError("Mismatched ZIP member name")
    data = raw[offset : offset + entry.compress_size]
    if entry.compress_type == 8:
        data = zlib.decompress(data, -15)
    elif entry.compress_type != 0:
        raise IOError("Unsupported source compression")
    if len(data) != entry.file_size or zlib.crc32(data) != entry.CRC:
        raise IOError("Source member CRC/length mismatch")
    return data


def shape(apple, out, workers):
    file = resource("raw", "CT_fdk_reconstructions.zip")
    entries = {
        int(Path(e.filename).stem.removeprefix("output")): e
        for e in members_for(file, apple)
    }
    hi = max(entries)
    levels = sorted(set(range(0, hi + 1, 8)) | {hi})
    folder = out / "masks"
    folder.mkdir(parents=True, exist_ok=True)

    def one(z):
        data = read_member(file, entries[z])
        mask = mask_from_tiff(data)
        path = folder / f"{z:04d}.png"
        Image.fromarray(mask).save(path, format="PNG", optimize=True)
        return mask, hashlib.sha256(data).hexdigest()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, levels))
    masks = np.stack([m for m, _ in rows])
    g = geometry(levels, masks)
    coarse = sorted(set(range(0, hi + 1, 16)) | {hi})
    indices = [levels.index(z) for z in coarse]
    g["coarse"] = geometry(coarse, masks[indices])["primary"]
    source_hashes = {entries[z].filename: h for z, (_, h) in zip(levels, rows)}
    g["raw_member_sha256"] = source_hashes
    local = INPUT / "exterior-masks.zip"
    matches = []
    if local.exists():
        with zipfile.ZipFile(local) as archive:
            prefix = str(apple) + "/"
            files = {n for n in archive.namelist() if n.startswith(prefix)}
            for z, m in zip(levels, masks):
                n = prefix + f"{z:04d}.png"
                if n in files:
                    reference = np.array(
                        Image.open(io.BytesIO(archive.read(n))), dtype=bool
                    )
                    if not np.array_equal(m, reference):
                        raise ValueError("Published mask differs from source replay")
                    matches.append(n)
            if files and len(files) != len(matches):
                raise ValueError("Plane list differs from bundle")
    g["published_masks_matched"] = len(matches)
    (out / "shape.json").write_text(json.dumps(g, indent=2, allow_nan=False) + "\n")
    return {"raw_CT_levels": len(levels), "published_masks_matched": len(matches)}


def blind_rotation(code, source):
    return (int(hashlib.sha256((source + code).encode()).digest()[0]) % 4) * 90


def cores(apple, out, workers):
    ledger = next(
        r
        for r in csv.DictReader((INPUT / "roster.csv").open())
        if int(r["apple"]) == apple
    )
    annotation = next(
        int(r["core_photo"])
        for r in csv.DictReader((INPUT / "photo-annotations.csv").open())
        if int(r["apple"]) == apple
    )
    base = ledger["R_id"]
    ct = resource("raw", "CT_fdk_reconstructions.zip")
    photo = resource("raw", "slice_photos_crop.zip")
    ct_rows = {
        int(Path(e.filename).stem.removeprefix("output")): e
        for e in members_for(ct, apple)
    }
    color_rows = {
        int(Path(e.filename).stem.split("_")[-1]): e for e in members_for(photo, apple)
    }
    hi = max(ct_rows)
    lo = math.floor(0.18 * hi / 8) * 8
    high = math.ceil(0.70 * hi / 8) * 8
    ct_jobs = [(z, ct_rows[z], ct, "CT") for z in range(lo, high + 1, 8)]
    color_jobs = [
        (n, e, photo, "photo")
        for n, e in sorted(color_rows.items())
        if abs(n - annotation) <= 3
    ]

    def one(job):
        z, entry, file, mode = job
        data = read_member(file, entry)
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size
            if mode == "CT":
                arr = np.asarray(im, np.float32)
                raw = ndimage.gaussian_filter(
                    arr[h // 2 - 144 : h // 2 + 144, w // 2 - 144 : w // 2 + 144], 1
                )
                pixels = np.uint8(np.clip((raw + 0.04) / 0.94, 0, 1) * 255 + 0.5)
                windowed = np.uint8(
                    np.clip((pixels.astype(float) - 11) / 209, 0, 1) * 255
                )
                view = Image.fromarray(windowed).rotate(blind_rotation(base, "fineCT"))
            else:
                view = (
                    im.convert("RGB")
                    .crop((w // 2 - 320, h // 2 - 320, w // 2 + 320, h // 2 + 320))
                    .rotate(blind_rotation(base, "rawColor"))
                )
            view.save(out / f"{mode}-{z:04d}.png")
        return entry.filename, hashlib.sha256(data).hexdigest()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        written = dict(pool.map(one, ct_jobs + color_jobs))
    (out / "member-sha256.json").write_text(json.dumps(written, indent=2) + "\n")
    return {
        "original_CT_core_levels": len(ct_jobs),
        "original_color_sections": len(color_jobs),
    }


def registered_cores(apple, out, workers):
    """Rebuild both original masked readings, including available peripheral cuts."""
    ledger = next(
        r
        for r in csv.DictReader((INPUT / "roster.csv").open())
        if int(r["apple"]) == apple
    )
    panels = resource("registration", "registered ct photo side-by-side view.zip")
    entries = sorted(
        members_for(panels, apple), key=lambda e: int(Path(e.filename).stem)
    )

    def one(entry):
        raw = read_member(panels, entry)
        level = int(Path(entry.filename).stem)
        with Image.open(io.BytesIO(raw)) as im:
            for method, x in [("P", 245), ("X", 674)]:
                core = im.crop((x - 67, 183, x + 67, 317))
                if method == "X":
                    core = ImageOps.autocontrast(core.convert("L"), cutoff=(1, 1))
                core.convert("RGB").rotate(blind_rotation(str(apple), method)).save(
                    out / f"{ledger[method + '_id']}-z{level:03d}.png"
                )
        return entry.filename, hashlib.sha256(raw).hexdigest()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        hashes = dict(pool.map(one, entries))
    (out / "member-sha256.json").write_text(json.dumps(hashes, indent=2) + "\n")
    return {"registered_sections": len(entries), "masked_core_images": 2 * len(entries)}


def photo_width(apple, out, cached_masks=None):
    f = resource("registration", "segmentation masks.zip")
    if cached_masks is not None:
        data = cached_masks.read_bytes()
    else:
        with urlopen(
            Request(f["links"]["self"], headers={"User-Agent": AGENT}), timeout=60
        ) as reply:
            data = reply.read(f["size"] + 1)
    if (
        len(data) != f["size"]
        or "md5:" + hashlib.md5(data).hexdigest() != f["checksum"]
    ):
        raise IOError("Invalid photo mask source")
    panels = resource("registration", "registered ct photo side-by-side view.zip")
    levels = sorted(int(Path(e.filename).stem) for e in members_for(panels, apple))
    peak = 0
    best = None
    with zipfile.ZipFile(io.BytesIO(data)) as masks:
        for z in levels:
            name = f"segmentation masks/used for registration/{apple}/Kanzi{apple}_slice_{z}.png"
            with Image.open(io.BytesIO(masks.read(name))) as im:
                arr = np.array(im.convert("L"))[::8, ::8] < 128
            labels, n = ndimage.label(arr, np.ones((3, 3)))
            if not n:
                continue
            v = np.bincount(labels.ravel())
            v[0] = 0
            body = ndimage.binary_fill_holes(labels == v.argmax())
            size = body.sum()
            if size > peak:
                peak = size
                best = (z, body)
    if best is None:
        raise ValueError("No released photo silhouette")
    result = {
        "apple": apple,
        "photo": best[0],
        "transverse_photo": caliper(np.argwhere(best[1])),
    }
    (out / "photo-width.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("apple", type=int)
    p.add_argument(
        "operation", choices=["shape", "cores", "registered-cores", "photo-width"]
    )
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument(
        "--photo-masks",
        type=Path,
        help="Optional local copy of the source segmentation masks ZIP; its published size and digest are checked",
    )
    args = p.parse_args()
    if args.photo_masks and args.operation != "photo-width":
        p.error("--photo-masks requires photo-width")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.operation == "photo-width":
        r = photo_width(args.apple, args.output, args.photo_masks)
    elif args.operation == "registered-cores":
        r = registered_cores(args.apple, args.output, args.workers)
    elif args.operation == "shape":
        r = shape(args.apple, args.output, args.workers)
    else:
        r = cores(args.apple, args.output, args.workers)
    print(json.dumps(r, sort_keys=True))
