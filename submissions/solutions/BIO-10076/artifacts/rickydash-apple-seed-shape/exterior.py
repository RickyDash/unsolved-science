"""Calibrated exterior masks and geometric measurements of the vertically mounted fruit."""

import io, math
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import ConvexHull, distance

SPACING = 0.1293
CONTOUR_THRESHOLD = 0.24
GRID = 4


def mask_from_tiff(data):
    with Image.open(io.BytesIO(data)) as im:
        scan = np.asarray(im, dtype=np.float32)
    smoothed = ndimage.gaussian_filter(scan, 2, mode="nearest")[::GRID, ::GRID]
    mask = smoothed > CONTOUR_THRESHOLD
    labels, num = ndimage.label(mask, np.ones((3, 3)))
    if num:
        areas = np.bincount(labels.ravel())
        areas[0] = 0
        mask = ndimage.binary_fill_holes(labels == areas.argmax())
        if mask.sum() < 16:
            mask[:] = False
    return mask


def widths(mask):
    y, x = np.nonzero(mask)
    hull = ConvexHull(np.column_stack([x, y]))
    pts = hull.points[hull.vertices]
    edges = np.roll(pts, -1, axis=0) - pts
    normals = (
        np.column_stack([-edges[:, 1], edges[:, 0]])
        / np.linalg.norm(edges, axis=1)[:, None]
    )
    low = np.ptp(pts @ normals.T, axis=0).min()
    high = distance.pdist(pts).max()
    return low / high


def geometry(z, masks):
    areas = masks.sum(axis=(1, 2))
    peak = np.where(areas == areas.max())[0]
    # The lexically first tied slice defines transverse caliper width.
    Y, X = np.indices(masks.shape[1:])
    cy, cx = np.mean([ndimage.center_of_mass(masks[j]) for j in peak], axis=0)
    r = math.sqrt(areas.max() / math.pi)
    rpos = np.hypot(X - cx, Y - cy) / r
    sec = (
        np.floor((np.arctan2(Y - cy, X - cx) % (2 * math.pi)) / (2 * math.pi / 36))
    ).astype(int) % 36
    relevant = (rpos >= 0.375) & (rpos <= 0.625)
    iy, ix = np.where(relevant)
    vals = masks[:, iy, ix]
    if not np.all(np.any(vals, axis=0)) or np.any(vals[[0, -1]]):
        raise ValueError("Annular edge not bracketed")
    first = np.argmax(vals, axis=0)
    last = len(z) - 1 - np.argmax(vals[::-1], axis=0)
    # A signed two-dimensional distance at the next interior/exterior level supplies a subplane crossing.
    fields = []
    for mask in masks:
        if not mask.any():
            field = np.full(len(iy), -float(max(mask.shape)))
        elif mask.all():
            field = np.full(len(iy), float(max(mask.shape)))
        else:
            inside = ndimage.distance_transform_edt(mask)
            outside = ndimage.distance_transform_edt(~mask)
            field = (inside - outside)[iy, ix] - np.where(mask[iy, ix], 0.5, -0.5)
        fields.append(field)
    fields = np.stack(fields)
    zz = np.asarray(z)
    inds = np.arange(len(iy))

    def boundary(a, b):
        fa = fields[a, inds]
        fb = fields[b, inds]
        return zz[a] + (zz[b] - zz[a]) * fa / (fa - fb)

    heights = (boundary(last, last + 1) - boundary(first, first - 1)) * SPACING
    summary = {}
    curves = {}
    for rad in (0.4, 0.5, 0.6):
        med = np.array(
            [
                np.median(
                    heights[(np.abs(rpos[iy, ix] - rad) <= 0.02) & (sec[iy, ix] == k)]
                )
                for k in range(36)
            ]
        )
        if not np.isfinite(med).all():
            raise ValueError("Empty azimuth sector")
        summary[str(rad)] = float(med.min() / med.max())
        curves[str(rad)] = med.round(7).tolist()
    return {
        "primary": summary["0.5"],
        "inner": summary["0.4"],
        "outer": summary["0.6"],
        "transverse": widths(masks[peak[0]]),
        "axis_cy": cy,
        "axis_cx": cx,
        "equiv_radius_mm": r * SPACING * GRID,
        "peak_z": int(z[peak[0]]),
        "first_surface_mm": float((zz[first].min()) * SPACING),
        "last_surface_mm": float((zz[last].max()) * SPACING),
        "annular_mask_reentries": int(
            np.sum(np.diff(vals.astype(int), axis=0) == 1) - len(iy)
        ),
        "curves_mm": curves,
    }
