"""Recover comparable before/after FIA seedling occurrence masks from field records."""
from collections import Counter, defaultdict
import csv
import io
import zipfile

SLOTS = {1, 2, 3, 4}
FIRE = {30, 31, 32}
FIELDS = ["pre_cn", "post_cn", "unit", "county", "plot", "forest_type", "pre_year",
          "post_year", "fire_year", "group", "pre_mask", "post_mask"]


def table(archive, name):
    with archive.open(name + ".csv") as raw, io.TextIOWrapper(raw, encoding="utf-8", newline="") as source:
        yield from csv.DictReader(source)


def location(plot):
    return tuple(plot[k] for k in ("STATECD", "UNITCD", "COUNTYCD", "PLOT"))


def plot_pairs(archive):
    annual = {s["CN"] for s in table(archive, "SURVEY") if s["ANN_INVENTORY"] == "Y"}
    plots = {}
    latest = {}
    for p in table(archive, "PLOT"):
        if (p["SRV_CN"] not in annual or p["PLOT_STATUS_CD"] != "1" or
                p["DESIGNCD"] not in {"1", "501", "502"} or p["MICROPLOT_LOC"] != "OFFSET" or
                p["QA_STATUS"] not in {"1", "7"} or not p["MEASYEAR"]):
            continue
        cn = p["CN"]
        if cn in plots:
            raise ValueError("Repeated plot visit " + cn)
        plots[cn] = p
        key = location(p)
        year = int(p["MEASYEAR"])
        if 2011 <= year <= 2025 and p["KINDCD"] == "2" and p["PREV_PLT_CN"]:
            order = (year, int(p["MEASMON"] or 0), int(p["MEASDAY"] or 0), int(cn))
            if key not in latest or order > latest[key][0]:
                latest[key] = (order, cn)
    pairs = []
    for _, cn in latest.values():
        new = plots[cn]
        old = plots.get(new["PREV_PLT_CN"])
        if (old and location(old) == location(new) and int(old["MEASYEAR"]) < int(new["MEASYEAR"])
                and float(new["REMPER"] or "0") > 0):
            pairs.append((old, new))
    return pairs, len(latest)


def habitat(archive, ids):
    subplots = defaultdict(dict)
    for row in table(archive, "SUBPLOT"):
        cn = row["PLT_CN"]
        if cn not in ids:
            continue
        s = int(row["SUBP"])
        if s in subplots[cn]:
            raise ValueError("Repeated subplot " + cn)
        subplots[cn][s] = row
    parts = defaultdict(list)
    for row in table(archive, "SUBP_COND"):
        if row["PLT_CN"] in ids:
            parts[row["PLT_CN"], int(row["SUBP"])].append(row)
    conditions = {(r["PLT_CN"], r["CONDID"]): r for r in table(archive, "COND")
                  if r["PLT_CN"] in ids}
    complete = {}
    for cn, slots in subplots.items():
        if set(slots) != SLOTS:
            continue
        centers = {s["MICRCOND"] for s in slots.values()}
        if len(centers) != 1:
            continue
        center = centers.pop()
        condition = conditions.get((cn, center))
        if not condition or condition["COND_STATUS_CD"] != "1" or condition["STDORGCD"] != "0":
            continue
        good = True
        for s, subplot in slots.items():
            records = parts[cn, s]
            if (subplot["SUBP_STATUS_CD"] != "1" or subplot["SUBPCOND"] != center or
                    len({r["CONDID"] for r in records}) != len(records) or
                    not any(r["CONDID"] == center for r in records)):
                good = False
                break
            for r in records:
                expected = 1 if r["CONDID"] == center else 0
                if any(not r[k] or float(r[k]) != expected for k in ("SUBPCOND_PROP", "MICRCOND_PROP")):
                    good = False
        if good:
            complete[cn] = condition
    return complete, subplots


def exposure(condition, pre, post):
    if any(condition["TRTCD" + i] != "0" for i in "123"):
        return "treatment_or_unknown", None
    codes = [condition["DSTRBCD" + i] for i in "123"]
    if not all(codes):
        return "disturbance_unknown", None
    events = [(int(c), condition["DSTRBYR" + str(i)]) for i, c in enumerate(codes, 1) if c != "0"]
    if not events:
        return "reference", None
    if any(c not in FIRE for c, _ in events):
        return "other_or_mixed_disturbance", None
    years = [int(y or 0) for _, y in events]
    if not all(pre < y <= post for y in years):
        return "fire_date_ambiguous", None
    return "fire", max(years)


def intervals(path):
    flow = Counter()
    with zipfile.ZipFile(path) as archive:
        pairs, flow["latest_remeasurement_locations"] = plot_pairs(archive)
        flow["linked_standard_pairs"] = len(pairs)
        ids = {p["CN"] for pair in pairs for p in pair}
        complete, subplots = habitat(archive, ids)
        masks = defaultdict(int)
        for r in table(archive, "SEEDLING"):
            cn = r["PLT_CN"]
            if (r["SPCD"] and float(r["SPCD"]) == 202 and cn in complete
                    and r["CONDID"] == complete[cn]["CONDID"]):
                if not r["TREECOUNT_CALC"]:
                    raise ValueError("Missing count on an eligible Douglas-fir record")
                if float(r["TREECOUNT_CALC"]) > 0:
                    s = int(r["SUBP"])
                    if s not in SLOTS:
                        raise ValueError("Unexpected Douglas-fir subplot")
                    masks[cn] |= 1 << (s - 1)
        result = []
        for old, new in pairs:
            pre, post = old["CN"], new["CN"]
            if pre not in complete or post not in complete:
                continue
            flow["both_complete_natural_forest"] += 1
            if any(r["PREV_SBP_CN"] and r["PREV_SBP_CN"] != subplots[pre][s]["CN"]
                   for s, r in subplots[post].items()):
                flow["conflicting_explicit_subplot_link"] += 1
                continue
            y0, y1 = int(old["MEASYEAR"]), int(new["MEASYEAR"])
            group, fy = exposure(complete[post], y0, y1)
            flow[group] += 1
            if group not in {"fire", "reference"}:
                continue
            ft = complete[pre]["FORTYPCD"]
            if not ft:
                flow["missing_baseline_type"] += 1
                continue
            vals = (pre, post, int(new["UNITCD"]), int(new["COUNTYCD"]), int(new["PLOT"]),
                    int(ft), y0, y1, fy, group, masks[pre], masks[post])
            result.append(dict(zip(FIELDS, vals)))
    return sorted(result, key=lambda r: int(r["post_cn"])), dict(sorted(flow.items()))
