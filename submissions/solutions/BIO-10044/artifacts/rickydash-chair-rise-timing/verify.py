"""Independent verification from the published XLS and coarsened CSVs."""
import argparse
import csv
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
from statistics import mean, median
from zipfile import ZipFile

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from python_calamine import CalamineWorkbook

from source import ROOT, verified_archive


def close(a, b):
    np.testing.assert_allclose(a, b, atol=1e-9, rtol=1e-10)


def check_inputs(bundle):
    items = json.loads((ROOT / "sources.json").read_text())
    paths = [x for x in bundle.namelist() if "__MACOSX" not in x]
    prefix = next(p.split("/")[0] for p in paths if p.endswith("/STS_human_labels/SitToStand_human_labels.xls"))
    standalone = []
    for item in items[1:]:
        suffix = item["url"].split("/" + prefix + "/")[1]
        data = bundle.read(prefix + "/" + suffix)
        assert hashlib.sha256(data).hexdigest() == item["sha256"]
        standalone.append(data)
    label_bytes, code, dictionary = standalone
    source = code.decode()
    assert "zz_which_joints = 4" in source
    assert re.search(r"elif zz_which_joints == 4:\s*head_joints = \[2, 1, 5\]", source)
    assert "y_joint = data[:, head_joint * 2 + 1]" in source
    assert "from sphere_utils import *" in source and not any(p.endswith("sphere_utils.py") for p in paths)
    assert "time (s)" in dictionary.decode() and "C to AZ, 50 columns" in dictionary.decode()
    with CalamineWorkbook.from_filelike(BytesIO(label_bytes)) as workbook:
        rows = workbook.get_sheet_by_index(0).to_python()
    assert rows[0][:5] == ["Transition ID","Participant ID number","PD_or_C",
                           "sts_whole_episode_duration","sts_final_attempt_duration"]
    labels = {(int(row[1]), row[2], int(row[0])): float(row[4]) for row in rows[1:]}
    assert len(labels) == len(rows)-1 == 403
    return prefix, labels


def independent_timing(t, trace):
    missing = ~np.isfinite(trace)
    if missing.mean() > 0.8486 or (~missing).sum() < 2:
        return (None, None)
    source_t, source_v = t[~missing], trace[~missing]
    count = int(np.floor(30*(t[-1]-t[0])+1e-6)) + 1
    if count < 13:
        return (None, None)
    grid = t[0] + np.arange(count)/30
    # Linear interpolation written as two-point weights with endpoint extension.
    right = np.clip(np.searchsorted(source_t, grid), 1, len(source_t)-1)
    left = right - 1
    ratio = np.clip((grid-source_t[left])/(source_t[right]-source_t[left]), 0, 1)
    upward = -((1-ratio)*source_v[left] + ratio*source_v[right])
    windows = sliding_window_view(np.pad(upward, (12,12), mode="edge"), 25)
    filtered = np.partition(windows, 12, axis=1)[:,12]
    view = sliding_window_view(filtered,11)
    derivative = sum(k*(view[:,5+k]-view[:,5-k]) for k in range(1,6)) * 30 / 110
    centers = grid[5:-5]
    outputs = []
    for lo,hi in ((2,6), (-np.inf,np.inf)):
        mask = (centers >= lo) & (centers <= hi) & (derivative > 1e-8)
        inds = np.flatnonzero(mask)
        if not len(inds):
            outputs.append(None)
            continue
        target = max(derivative[inds])
        peak = next(i for i in inds if derivative[i] >= target-1e-9)
        first = last = peak
        while first > 0 and derivative[first-1] > 1e-8:
            first -= 1
        while last+1 < len(derivative) and derivative[last+1] > 1e-8:
            last += 1
        bounded = first > 0 and last+1 < len(derivative)
        outputs.append((last-first+1)/30 if bounded else None)
    return tuple(outputs)


def independent_records(bundle):
    prefix, labels = check_inputs(bundle)
    output = {}
    for key, gold in labels.items():
        person, group, event = key
        name = f"{prefix}/SitToStand/Data/STS_2D_skeletons_coarsened/Pt{person}_{group}_n_{event}.csv"
        reader = csv.reader(StringIO(bundle.read(name).decode("utf-8")))
        header = [c.strip() for c in next(reader)]
        assert header[:6] == ["# frame number","time (s)","x0","y0","x1","y1"]
        data = np.array([[float(c) for c in row] for row in reader if row])
        assert data.shape[1] == 52
        frame, time = data[:,0], data[:,1]
        assert time[0] == 0 and np.all(np.diff(time)>0) and np.all(np.diff(frame)==1)
        y = data[:,3::2].copy()
        y[y == 0] = np.nan
        estimates, chosen = {}, {}
        for label, candidates in (("literal",(1,0,4)), ("named",(2,1,5))):
            joint = min(candidates,key=lambda j: int(np.isnan(y[:,j]).sum()))
            chosen[label] = int(joint)
            estimates[label] = independent_timing(time, y[:,joint])
        parts = y[:,[0,15,16,17,18,1,2,5]]
        counts = np.isfinite(parts).sum(1)
        combined = np.divide(np.nansum(parts,axis=1), counts,
                             out=np.full(len(parts),np.nan), where=counts>0)
        estimates["eight"] = independent_timing(time, combined)
        output[key] = gold, estimates, chosen
    return output


def interval(values, valid=None):
    if valid is not None:
        values = values[valid]
    # Linear interpolation of two sorted bootstrap order statistics per tail.
    values = np.sort(values)
    out = []
    for q in (0.025,0.975):
        index = (len(values)-1)*q
        frac = index % 1
        out.append(values[int(index)]*(1-frac) + values[int(np.ceil(index))]*frac)
    return out


def verify_common(records, w, methods, expected):
    valid = [(k,obs,pr,joints) for k,(obs,pr,joints) in sorted(records.items())
             if all(pr[m][w] is not None for m in methods)]
    pp = sorted(set(k[0] for k,_,_,_ in valid))
    assert len(valid) == expected["paired_episodes"] and len(pp) == expected["people"]
    changes = [abs(pr["literal"][w]-pr["named"][w]) for _,_,pr,_ in valid]
    assert sum(c > 1/60 for c in changes) == expected["episodes_with_different_timing"]
    close(np.quantile(changes,[0.5,0.9]),expected["absolute_timing_change_median_p90_seconds"])
    assert sum(j["literal"] != j["named"] for _,_,_,j in valid) == expected["episodes_selecting_different_joint"]
    centers = np.array([median(v[0] for k,v in records.items() if k[0]==p) for p in pp])
    losses = {}
    for m in (*methods,"held_out_median"):
        by_person, bias = [], []
        for i,p in enumerate(pp):
            fallback = median(centers[j] for j in range(len(pp)) if j!=i)
            errors = [(fallback if m=="held_out_median" else pr[m][w])-obs
                      for k,obs,pr,joints in valid if k[0]==p]
            by_person.append(mean(abs(e) for e in errors))
            bias.append(mean(errors))
        losses[m] = np.array(by_person)
        close(mean(by_person),expected["errors_seconds"][m]["mae"])
        close(mean(bias),expected["errors_seconds"][m]["signed"])
    diff = losses["literal"]-losses["named"]
    close(mean(diff),expected["mae_gain_seconds"])
    deletes = [mean(np.delete(diff,i)) for i in range(len(pp))]
    close([min(deletes),max(deletes)],expected["delete_one_gain_range"])
    rng = np.random.Generator(np.random.PCG64(10044))
    samples = rng.integers(0,len(pp),(20_000,len(pp)))
    counts = np.stack([(samples==i).sum(1) for i in range(len(pp))],axis=1)
    close(interval((counts*diff).sum(1)/len(pp)),expected["gain_percentile_95"])
    close(mean(losses["held_out_median"]-losses["named"]),expected["gain_over_held_out_median_seconds"])
    # Weighted order statistics after deleting all test copies, independent of nanmedian.
    resampled = np.zeros(len(samples))
    usable = counts.max(1) < len(pp)
    for i,p in enumerate(pp):
        order = [j for j in np.argsort(centers,kind="stable") if j != i]
        running = np.cumsum(counts[:,order],axis=1)
        n = running[:,-1]
        j1 = np.argmax(running > ((n-1)//2)[:,None],axis=1)
        j2 = np.argmax(running > (n//2)[:,None],axis=1)
        pred = (centers[order][j1]+centers[order][j2])/2
        measured = np.array([obs for k,obs,pr,j in valid if k[0]==p])
        losses_b = np.abs(pred[:,None]-measured).mean(1)
        resampled += counts[:,i]*(losses_b-losses["named"][i])
    assert int(usable.sum()) == expected["refitted_median_valid_draws"]
    close(interval(resampled/len(pp),usable),expected["gain_over_held_out_median_percentile_95"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,default=ROOT / ".data" / "remap-open.zip")
    parser.add_argument("--result",type=Path,default=ROOT / "result.json")
    args = parser.parse_args()
    from analysis import camera_records
    with ZipFile(verified_archive(args.archive)) as bundle:
        independent = independent_records(bundle)
        primary = camera_records(bundle)
    assert len(independent) == len(primary) == 403
    for row in primary:
        key = (row["person"],row["cohort"],row["event"])
        gold, estimates, selected = independent[key]
        close(gold,row["gold"])
        for i,window in enumerate(("aligned","whole_clip")):
            for method, values in estimates.items():
                assert values[i] == row[window][method], (key,window,method)
        assert all(selected[m] == row["trace"][m] for m in selected)
    result = json.loads(args.result.read_text())
    for group in ("PD","C"):
        rows = {k:v for k,v in independent.items() if k[1]==group}
        saved = result[group]
        assert saved["labeled_episodes"] == len(rows)
        assert saved["people"] == len(set(k[0] for k in rows))
        for i,w in enumerate(("aligned","whole_clip")):
            data = saved[w]
            for m,n in data["timed_episodes"].items():
                assert sum(v[1][m][i] is not None for v in rows.values()) == n
            verify_common(rows,i,("literal","named"),data["shoulder_comparison"])
            verify_common(rows,i,("literal","named","eight"),data["three_way_comparison"])
    print("Verified archive and component hashes, 403 clinician links, 2,418 timing outcomes "
          "including missing estimates, and all participant-level statistics and bootstrap intervals.")


if __name__ == "__main__":
    main()
