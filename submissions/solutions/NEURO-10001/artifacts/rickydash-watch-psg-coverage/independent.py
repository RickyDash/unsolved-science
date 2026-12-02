"""Replay the time bins against the 2019 source and independently check the paired statistics."""
import argparse
import ast
import hashlib
import io
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from sources import Nights, prepare

def confirm_source_versions(cache):
    methods = {"raw_data_processor": ("get_intersecting_interval","get_valid_epochs","get_valid_epoch_dictionary"),
               "motion_service": ("load_raw","load","crop","write"),
               "heart_rate_service": ("load_raw","load","crop","write"),
               "psg_service": ("read_precleaned","crop","write","load_cropped_array"),
               "psg_label_service": ("build","load","write"),
               "sleep_metrics_calculator": ("get_tst","get_wake_after_sleep_onset","get_sleep_onset_latency"),
               "utils": ("remove_repeats",)}
    for file, names in methods.items():
        def definitions(prefix):
            tree=ast.parse((cache/(prefix+file+".py")).read_text())
            return {m.name:ast.dump(m,include_attributes=False) for m in ast.walk(tree)
                    if isinstance(m,ast.FunctionDef) and m.name in names}
        old, new = definitions("aug-"), definitions("2019-")
        assert set(old)==set(names) and old==new
    return sum(len(names) for names in methods.values())

def upstream_dictionary(cache):
    # prepare() verifies this exact 2019 source before extracting the single numerical method.
    src = ast.parse((cache/"2019-raw_data_processor.py").read_text())
    cls = next(node for node in src.body if isinstance(node, ast.ClassDef) and node.name == "RawDataProcessor")
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "get_valid_epoch_dictionary")
    method.decorator_list = []
    scope = {"np": np, "Epoch": SimpleNamespace(DURATION=30)}
    exec(compile(ast.Module(body=[method],type_ignores=[]), "<pinned-epoch-method>", "exec"), scope)
    return scope[method.name]

def keyset(times, anchor, original, text_roundtrip=False):
    if text_roundtrip:
        # Six-decimal serialization can change bins only within one microsecond of an edge.
        edge = np.mod(times-anchor, 30.0)
        near = (edge < 1e-6) | (edge > 30-1e-6)
        times = times.copy()
        times[near] = [float("%f" % value) for value in times[near]]
    keys = times - np.mod(times-anchor, 30)
    unique, first = np.unique(keys, return_index=True)
    # One representative per key suffices: the upstream method writes True for every repeated key.
    result = original(times[first], anchor)
    assert set(result) == set(unique)
    return set(result)

def compute_night(bundle, sid, original):
    labels = np.loadtxt(io.BytesIO(bundle.read("labels",sid)), dtype=int)
    clock = labels[0,0] + np.arange(len(labels))*30
    assert np.array_equal(clock, labels[:,0])
    stage = labels[:,1]
    vals = {}
    for name, delim in (("heart_rate", ","), ("motion", None)):
        x = np.loadtxt(io.BytesIO(bundle.read(name,sid)), delimiter=delim)
        raw_times = x[:,0].copy()
        # Match dropping one numeric row on entering the raw sensor CSV readers,
        # then distinct full rows sorted by time, exactly as in remove_repeats.
        clean = np.unique(x[1:], axis=0)
        vals[name] = (raw_times, clean[:,0])
    rt, h = vals["heart_rate"]
    mt, m = vals["motion"]
    start = max(clock[0], h.min(), m.min())
    stop = min(clock[-1], h.max(), m.max())
    selected = [(int(t),int(s)) for t,s in zip(clock,stage) if start<=t<stop]
    dropped_psg = selected[0][0]
    anchor = selected[1][0]
    def read_crop(t):
        return keyset(t[(t>=start)&(t<stop)][1:], anchor, original, text_roundtrip=True)
    hr, mot = read_crop(h), read_crop(m)
    both_raw = (keyset(rt,clock[0],original), keyset(mt,clock[0],original))
    start_all = max(clock[0],rt.min(),mt.min())
    stop_all = min(clock[-1],rt.max(),mt.max())
    hr_all = keyset(rt[(rt>=start_all)&(rt<stop_all)],clock[0],original)
    mt_all = keyset(mt[(mt>=start_all)&(mt<stop_all)],clock[0],original)
    reference, idx, clean_reference = [], [], []
    no_header = [0,0]
    counts, physical = [Counter(),Counter()], [[0]*4 for _ in range(2)]
    first_found = False
    for i,(time,score) in enumerate(zip(clock,stage)):
        if score < 0:
            continue
        reference.append(int(score))
        group = int(score > 0)
        real_h, real_m = time in both_raw[0], time in both_raw[1]
        where = 0 if real_h and real_m else 1 if real_m else 2 if real_h else 3
        physical[group][where] += 1
        if start_all<=time<stop_all and time in hr_all and time in mt_all:
            no_header[group] += 1
        if not start<=time<stop:
            why = "outside_shared_extent"
        elif time == dropped_psg:
            why = "first_cropped_psg_row"
        elif time not in hr or time not in mot:
            if time in mot:
                why = "no_heart_rate_despite_motion"
            elif time in hr:
                why = "no_motion_despite_heart_rate"
            else:
                why = "neither_sensor"
        elif not first_found:
            first_found = True
            why = "first_valid_label_read_as_header"
        else:
            why = "kept"
            idx.append(i)
            clean_reference.append(int(score))
        counts[group][why] += 1
    def mins(y):
        first = next(i for i,s in enumerate(y) if s)
        return np.array([sum(s>0 for s in y), y[first:].count(0), first])/2
    return {"counts":counts,"physical":physical,"headerless":no_header,"indices":idx,
            "full":mins(reference),"selected":mins(clean_reference),"unknown":int(sum(stage<0)),
            "elapsed_sol":float((clock[np.flatnonzero(stage>0)[0]]-clock[0])/60)}

def close(x,y):
    np.testing.assert_allclose(x,y,rtol=0,atol=6e-8)

def verify(cache, expected):
    versions = confirm_source_versions(cache)
    method = upstream_dictionary(cache)
    digest = hashlib.sha256()
    with Nights(cache) as bundle:
        nights = [compute_night(bundle,s,method) for s in bundle.subjects]
    for n in nights:
        indices = n["indices"]
        digest.update(len(indices).to_bytes(4,"little"))
        for i in indices:
            digest.update(int(i).to_bytes(4,"little"))
    assert digest.hexdigest()==expected["retained_indices_sha256"]
    keys=("wake","sleep")
    total, loss = np.zeros((len(nights),2)), np.zeros((len(nights),2))
    for i,key in enumerate(keys):
        counts = sum((n["counts"][i] for n in nights),Counter())
        want = expected["stage"][key]
        assert all(counts[k]==v for k,v in want["reason_counts"].items())
        assert sum(counts.values())==want["full"] and counts["kept"]==want["kept"]
        close(np.sum([n["physical"][i] for n in nights],axis=0),want["raw_both_motion_only_hr_only_neither"])
        total[:,i] = [sum(n["counts"][i].values()) for n in nights]
        loss[:,i] = [sum(n["counts"][i].values())-n["counts"][i]["kept"] for n in nights]
    close(np.sum([n["headerless"] for n in nights],axis=0),expected["headerless_epoch_counts_wake_sleep"])
    full=np.stack([n["full"] for n in nights])
    sel=np.stack([n["selected"] for n in nights])
    diff=full-sel
    observed=(loss[:,0]/total[:,0])-(loss[:,1]/total[:,1])
    close(observed.mean(),expected["equal_night_wake_minus_sleep_fraction_lost"])
    close(-np.diff(loss.sum(axis=0)/total.sum(axis=0))[0],expected["pooled_wake_minus_sleep_fraction_lost"])
    assert np.sum(observed>0)==expected["nights_with_greater_wake_loss_fraction"]
    rng=np.random.default_rng(expected["seed"])
    boot=[]
    for _ in range(expected["draws"]):
        n=len(nights)
        w=np.bincount(rng.choice(n,n),minlength=n)
        pooled=(w@loss)/(w@total)
        boot.append([pooled[0]-pooled[1],w@observed/n,*(w@diff/n)])
    intervals=np.percentile(boot,[2.5,97.5],axis=0).T
    close(intervals[:2],[expected["pooled_difference_interval"],expected["equal_night_difference_interval"]])
    for j,key in enumerate(("tst_minutes","waso_minutes","sol_minutes_counted")):
        want=expected["reference_metrics"][key]
        close([full[:,j].mean(),sel[:,j].mean(),diff[:,j].mean(),np.median(diff[:,j])],
              [want["full_mean"],want["retained_mean"],want["mean_loss"],want["median_loss"]])
        close(intervals[j+2],want["bootstrap_mean_loss_interval"])
    printed=subprocess.run(["pdftotext","-layout",str(cache/"study.pdf"),"-"],check=True,
                           capture_output=True,text=True).stdout
    mean=float(re.search(r"(?m)^\s*TST \(minutes\)\s+([\d.]+)\s+\(",printed)[1])
    pub=expected["published_reference"]
    assert mean==pub["table1_mean_tst"]
    unknown=sum(n["unknown"] for n in nights)
    max_minutes=full[:,0].sum()+unknown/2
    close(max_minutes/len(nights),pub["max_released_mean_tst_including_unscored"])
    candidates=[i for i in range(int(2*mean*len(nights))-3,int(2*mean*len(nights))+4)
                if round(i/(2*len(nights)),2)==mean]
    assert candidates==pub["compatible_original_sleep_epoch_totals"]
    close(min(candidates)/2-max_minutes,pub["min_group_minutes_beyond_released_possible_sleep"])
    return {"nights":len(nights),"identical_August_and_December_methods":versions,"source_files_checked":3*len(nights),"retained_indices_sha256":digest.hexdigest(),
            "two_class_epoch_counts_matched":True,"reason_counts_matched":True,"bootstrap_draws_matched":len(boot),
            "table1_tst_from_published_pdf":mean,"headerless_comparison_total_epochs":sum(expected["headerless_epoch_counts_wake_sleep"])}

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache",type=Path)
    parser.add_argument("--result",type=Path,default=Path(__file__).with_name("result.json"))
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    prepare(args.cache)
    output=json.dumps(verify(args.cache,json.loads(args.result.read_text())),indent=2)+"\n"
    if args.out:
        args.out.write_text(output)
    else:
        print(output,end="")
