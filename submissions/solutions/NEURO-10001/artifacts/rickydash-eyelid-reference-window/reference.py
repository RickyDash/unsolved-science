"""Build the measured button-response references. Times are relative milliseconds."""
import numpy as np


# Four output timescales, with one instantaneous response for the first head.
SCALES = (5, 15, 30, 60)


def calibration(sessions):
    morning = {s.person: (1. / s.raw).mean() for s in sessions if s.visit == 1}
    assert len(morning) == len({s.person for s in sessions})
    # The Lua loader stores per-person morning means as FloatTensor for this grand mean.
    population = np.asarray(list(morning.values()), dtype=np.float32).mean(dtype=np.float64)
    return morning, population


def normalized(s, morning, population):
    rate = np.reciprocal(s.raw.astype(np.float32))
    rate -= np.float32(morning[s.person])
    rate += np.float32(population)
    return np.reciprocal(rate)


def classes(times):
    assert np.isfinite(times).all()
    return np.where(times <= 400, 0, np.where(times >= 500, 2, 1)).astype(np.int8)


def targets(s, norm, upper=3, lower="adjusted", exact_anchor=False):
    # Source iterates from the FIRST qualifying start through the LAST qualifying onset.
    # A very long adjusted time can make starts nonmonotone. Prefix maxima preserve first hit.
    if lower == "adjusted":
        ends = np.maximum(s.onset, s.onset + norm.astype(np.float64))
    elif lower == "recorded":
        ends = s.onset + s.raw
    elif lower == "onset":
        ends = s.onset
    else:
        raise ValueError(lower)
    prefix_max = np.maximum.accumulate(ends)
    anchor = s.frames[s.use] / 1800.
    if exact_anchor:
        hi = s.onset[s.use] + 1000 * upper
    else:
        hi = (anchor + upper / 60.) * 60000.
    right = np.searchsorted(s.onset, hi, side="left" if lower == "onset" else "right")
    reciprocals = np.reciprocal(norm).astype(np.float64)
    sums = np.r_[0., np.cumsum(reciprocals)]
    first = norm[s.use]
    labels = [classes(first)]
    for scale in SCALES[1:]:
        lo = s.onset[s.use] - 1000 * scale if exact_anchor else (anchor - scale / 60.) * 60000.
        left = np.searchsorted(prefix_max, lo, side="left")
        assert np.all(right > left)
        harmonic = (right - left) / (sums[right] - sums[left])
        labels.append(classes(harmonic.astype(np.float32)))
    return np.column_stack(labels)
