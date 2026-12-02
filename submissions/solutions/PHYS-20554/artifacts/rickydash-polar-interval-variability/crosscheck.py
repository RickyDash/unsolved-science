"""Independent comparison of native indices, F1 and variability in all 104 windows."""
import argparse
import json
import math
from pathlib import Path
from statistics import fmean

import numpy as np
from scipy.signal import correlate
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching
import wfdb


def native_index(raw, aligned):
    # Every candidate receives its full sum of squared deviations, with no clipping.
    width = len(aligned)
    prefix = np.r_[0, np.cumsum(raw**2)]
    scores = prefix[width:] - prefix[:-width] - 2 * correlate(raw, aligned, mode="valid")
    return int(np.argmin(scores))


def verify_fields(row, ref, polar, raw):
    delta = np.abs(ref[:, None] - polar[None, :]) / 256
    for tolerance, key in [(0.05, "hits_50ms"), (13/256, "hits_nearest_sample_tolerance")]:
        eligible = csr_matrix(delta <= tolerance)
        matching = maximum_bipartite_matching(eligible, perm_type="column")
        assert np.count_nonzero(matching >= 0) == row[key]
    assert math.isclose(row["f1"], 2 * row["hits_50ms"] / (len(ref) + len(polar)))
    native = native_index(raw, np.diff(polar) * (1000/256))
    assert native == row["raw_start_interval_zero_based"]
    excerpts = [raw[native:native + len(polar) - 1], np.diff(ref) * (1000/256),
                np.diff(polar) * (1000/256)]
    for intervals, key in zip(excerpts, ["polar_raw", "ecg", "polar_aligned"]):
        ms = math.sqrt(fmean((float(b) - float(a))**2 for a, b in zip(intervals[:-1], intervals[1:])))
        assert math.isclose(ms, row[f"{key}_rmssd_ms"], abs_tol=1e-9)
        if key in ("polar_raw", "ecg"):
            assert math.isclose(60000/fmean(intervals), row[f"{key}_mean_hr_bpm"], abs_tol=1e-9)


def main(root, results):
    groups = [("five_minutes", 0), ("central_four_minutes", 30)]
    notes = ["FAROS_Marker/Rest", "Manual/Walking", "FAROS_Marker/2-Back", "Manual/Running"]
    phases = ["standing", "walking", "two_back", "uphill"]
    checked = 0
    for hea in sorted((root / "generated_data").glob("x*.hea")):
        prefix = str(hea.with_suffix(""))
        header = wfdb.rdheader(prefix)
        view = np.memmap(hea.with_suffix(".dat"), mode="r", dtype="<i2",
                         shape=(header.sig_len, header.n_sig))
        indicator = view[:, header.sig_name.index("POLAR/RR_filtered")]
        polar = np.flatnonzero(indicator == 32767)
        ref = wfdb.rdann(prefix, "atr").sample
        aux = wfdb.rdann(prefix, "aux")
        native = (root / "raw_data" / f"{hea.stem}_POLAR.hrm").read_text()
        raw = np.fromstring(native.partition("[HRData]")[2].strip(), sep=" ", dtype=float)
        for group, trim in groups:
            for phase, note in zip(phases, notes):
                row, = [r for r in results[group]["windows"]
                        if (r["record"], r["phase"]) == (hea.stem, phase)]
                origin, = [v for v, n in zip(aux.sample, aux.aux_note) if n == note]
                bounds = origin + 256 * np.array([trim, 300-trim])
                a, b = np.searchsorted(ref, bounds)
                c, d = np.searchsorted(polar, bounds)
                assert (b - a, d - c) == (row["n_ecg"], row["n_polar"])
                verify_fields(row, ref[a:b], polar[c:d], raw)
                checked += 1
    assert checked == 104
    for group, _ in groups:
        g = results[group]
        for key, subset in [("all", g["windows"]),
                            ("f1_at_least_099", [r for r in g["windows"] if r["f1"] >= 0.99])]:
            errors = [abs(r["ecg_rmssd_ms"] - r["polar_raw_rmssd_ms"]) for r in subset]
            assert len(errors) == g[key]["windows"]
            assert g[key]["over_ms"] == {str(t): sum(e > t for e in errors) for t in (5, 10, 20)}
    print(f"Verified {checked} windows, native interval locations, one-to-one counts, HR and RMSSD.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("result", nargs="?", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    main(args.directory, json.loads(args.result.read_text()))
