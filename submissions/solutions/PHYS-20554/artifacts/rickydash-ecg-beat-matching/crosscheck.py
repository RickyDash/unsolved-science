#!/usr/bin/env python3
"""Construct extremal detections and verify counts using sparse bipartite matching."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat
from scipy.signal import butter, find_peaks, sosfiltfilt
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching


def graph_scores(reference, detections, radius):
    # Integers and open intervals. Each matrix entry is an admissible association.
    starts = np.searchsorted(detections, reference - radius, side="right")
    ends = np.searchsorted(detections, reference + radius, side="left")
    rows = np.repeat(np.arange(len(reference)), ends - starts)
    cols = np.array([j for a, b in zip(starts, ends) for j in range(a, b)], dtype=int)
    graph = csr_matrix((np.ones(len(cols), dtype=bool), (rows, cols)),
                       shape=(len(reference), len(detections)))
    matching = maximum_bipartite_matching(graph, perm_type="column")
    return int(np.count_nonzero(ends > starts)), int(np.count_nonzero(matching != -1))


def witness(reference):
    # Sweep from right to left in doubled ECG samples. The center of each
    # group's extreme annotations is strictly within radius of every member.
    centers = []
    j = len(reference)
    while j:
        last = reference[j - 1]
        start = int(np.searchsorted(reference, last - 210, side="right"))
        centers.append(last + reference[start])
        j = start
    return np.array(centers[::-1])


def crosscheck(directory, summary):
    band = butter(3, [0.5, 5], btype="bandpass", fs=64, output="sos")
    for activity, target in summary["activities"].items():
        filename = directory / f"ppg_dalia_{activity}_data.mat"
        data = loadmat(filename, simplify_cells=True, variable_names=["data"])["data"]
        bound = 0
        baseline = {0: [0, 0], 250: [0, 0]}
        for item in data:
            reference = np.unique(np.asarray(item["ecg"]["rpeaks"], dtype=np.int64))
            test = witness(reference)
            covered, paired = graph_scores(2 * reference, test, 210)
            assert covered == len(reference) and paired == len(test)
            bound += covered - paired
            optical = sosfiltfilt(band, item["ppg"]["v"])
            peaks = find_peaks(optical, distance=20)[0] * 175
            for lag, totals in baseline.items():
                ref_ticks = (reference - 1) * 16 + lag * 11200 // 1000
                hits, matches = graph_scores(ref_ticks, peaks, 1680)
                totals[0] += hits
                totals[1] += matches
        assert target["maximum_extra_hits"] == bound
        for lag, (hits, matches) in baseline.items():
            assert hits == target[f"reference_hits_lag_{lag}ms"]
            assert matches == target[f"one_to_one_lag_{lag}ms"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data_dir", type=Path)
    p.add_argument("result", type=Path)
    args = p.parse_args()
    crosscheck(args.data_dir, json.loads(args.result.read_text()))
    print("Sparse matching confirmed the sharp witnesses and both wrist-signal comparisons.")
