"""Independent exterior calculation using nearest-neighbour trees and a monotone hull."""

from pathlib import Path
from collections import defaultdict
import json, math
from PIL import Image
import numpy as np
from scipy.spatial import cKDTree
from statistics import median


def caliper(points):
    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def half(points):
        st = []
        for p in points:
            while len(st) > 1 and cross(st[-2], st[-1], p) <= 0:
                st.pop()
            st.append(p)
        return st

    # Only column extrema can be on the hull.
    grouped = defaultdict(list)
    for y, x in points:
        grouped[int(x)].append(int(y))
    extremes = sorted(
        set((x, y) for x, values in grouped.items() for y in (min(values), max(values)))
    )
    hull = half(extremes)[:-1] + half(reversed(extremes))[:-1]
    diameter = max(math.dist(p, q) for i, p in enumerate(hull) for q in hull[i + 1 :])
    breadth = []
    for i, p in enumerate(hull):
        q = hull[(i + 1) % len(hull)]
        breadth.append(max(abs(cross(p, q, v)) / math.dist(p, q) for v in hull))
    return min(breadth) / diameter


def independent(folder, step):
    files = sorted(folder.glob("*.png"), key=lambda f: int(f.stem))
    hi = int(files[-1].stem)
    zs = sorted(set(range(0, hi + 1, step)) | {hi})
    masks = [np.array(Image.open(folder / f"{z:04d}.png"), dtype=bool) for z in zs]
    sizes = [np.count_nonzero(m) for m in masks]
    maxsize = max(sizes)
    largest = [i for i, n in enumerate(sizes) if n == maxsize]
    means = [np.argwhere(masks[i]).mean(axis=0) for i in largest]
    cy, cx = np.mean(means, axis=0)
    r = math.sqrt(maxsize / math.pi)
    look = defaultdict(list)
    pixels = []
    for y in range(masks[0].shape[0]):
        for x in range(masks[0].shape[1]):
            radius = math.hypot(x - cx, y - cy) / r
            target = next((t for t in (0.4, 0.5, 0.6) if abs(radius - t) <= 0.02), None)
            if target is None:
                continue
            angle = math.atan2(y - cy, x - cx) % (2 * math.pi)
            pos = [j for j, b in enumerate(masks) if b[y, x]]
            if not pos or pos[0] == 0 or pos[-1] == len(masks) - 1:
                raise ValueError("Unbracketed")
            a, b = pos[0], pos[-1]
            idx = len(pixels)
            pixels.append(
                (target, int(math.floor(angle / (2 * math.pi / 36))) % 36, a, b, (y, x))
            )
            for layer in (a - 1, a, b, b + 1):
                look[layer].append(idx)
    signed = {}
    for layer, indices in look.items():
        mask = masks[layer]
        for state in [False, True]:
            inds = [i for i in indices if bool(mask[pixels[i][-1]]) == state]
            if not inds:
                continue
            opp = np.argwhere(mask != state)
            if not len(opp):
                d = np.full(len(inds), max(mask.shape), dtype=float)
            else:
                tree = cKDTree(opp)
                d = tree.query([pixels[i][-1] for i in inds])[0] - 0.5
            for i, val in zip(inds, d):
                signed[(layer, i)] = float(val if state else -val)
    by = defaultdict(list)
    for i, (rad, sec, a, b, _) in enumerate(pixels):

        def interpolate(j, k):
            v, w = abs(signed[(j, i)]), abs(signed[(k, i)])
            return (zs[j] * w + zs[k] * v) / (v + w)

        height = (interpolate(b, b + 1) - interpolate(a - 1, a)) * 0.1293
        by[(rad, sec)].append(height)
    res = {}
    for rad, key in [(0.4, "inner"), (0.5, "primary"), (0.6, "outer")]:
        heights = [median(by[rad, k]) for k in range(36)]
        res[key] = min(heights) / max(heights)
    res["transverse"] = caliper(np.argwhere(masks[largest[0]]))
    return res


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("folders", nargs="+", type=Path)
    p.add_argument("--step", type=int, default=8)
    args = p.parse_args()
    for folder in args.folders:
        recovered = independent(folder, args.step)
        print(
            json.dumps(
                {"folder": str(folder), "axial_step": args.step, **recovered},
                sort_keys=True,
            )
        )
