"""Evaluate held-out GloPL pollen-supplementation contrasts in consecutive years."""
import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
import gzip
import json
from math import isfinite
from pathlib import Path
import re
from statistics import mean, median
import numpy as np

HERE = Path(__file__).resolve().parent
SEED = 10076
PANELS = ("primary", "exact_notes", "include_zero_corrected", "all_consecutive", "whole_plant")
METHODS = ("local", "historical", "midpoint", "zero")
AUDIT_FIELDS = ("case_id", "study", "endpoint", "hand_arm", "hand_mean", "natural_mean",
                "published_flag", "zero_in_either_arm", "published_log_response")


def single_year(value):
    return int(value) if re.fullmatch(r"(?:19|20)\d{2}", value) else None


def normalized_note(value, year):
    note = re.sub(rf"(?<!\d){year}(?!\d)", "", value.casefold())
    return " ".join(re.findall(r"[^\W_]+", note))


@dataclass(frozen=True)
class Case:
    number: str
    study: str
    publication: str
    published: int
    species: str
    population: str
    latitude: float | None
    longitude: float | None
    field_year: int | None
    endpoint: str
    level: str
    note: str
    effect: float
    corrected: bool

    def can_repeat(self):
        return (self.field_year is not None and self.field_year <= self.published
                and self.population.isdigit() and self.latitude is not None
                and self.longitude is not None)

    def key(self, exact):
        annotation = self.note if exact else normalized_note(self.note, self.field_year)
        return (self.study, self.species, self.population, self.latitude, self.longitude,
                self.endpoint, self.level, annotation)


def coordinate(value, bound):
    try:
        v = float(value)
    except ValueError:
        return None
    return v if isfinite(v) and abs(v) <= bound else None


def read_cases(path):
    opener = gzip.open if path.suffix == ".gz" else open
    counts = Counter()
    cases = []
    flag_audit = []
    seen = set()
    with opener(path, "rt", encoding="latin1", newline="") as source:
        for row in csv.DictReader(source):
            counts["source_records"] += 1
            number = row["unique_number"]
            if number in seen:
                raise ValueError("Repeated source identifier " + number)
            seen.add(number)
            endpoint, arm = row["PL_Effect_Size_Type1"], row["PL_Effect_Size_Type2"]
            natural = float(row["Natural_X_" + endpoint])
            hand = float(row[arm + "_X_" + endpoint])
            if not (isfinite(natural) and isfinite(hand) and min(natural, hand) >= 0
                    and row["Constant_added"] in ("TRUE", "FALSE")):
                raise ValueError("Invalid treatment means or correction flag for " + number)
            corrected = min(natural, hand) == 0
            counts["source_zero_arm_cases"] += int(corrected)
            if corrected != (row["Constant_added"] == "TRUE"):
                flag_audit.append(dict(zip(AUDIT_FIELDS, (number, row["unique_study_number"], endpoint,
                    arm, hand, natural, row["Constant_added"], corrected, float(row["PL_Effect_Size"])))))
            if row["Included_Bennett_et_al_meta_analysis"] != "yes":
                continue
            counts["curator_included"] += 1
            if row["PL_Effect_Size_Type2"] != "Sup":
                continue
            counts["open_supplement"] += 1
            if row["Emasculated_treatment"] != "no":
                continue
            counts["explicit_no_emasculation"] += 1
            published = single_year(row["Year"])
            species = row["Species_accepted_names"]
            level = row["Level_of_Supplementation"]
            if published is None or species in ("", "NA") or level in ("", "NA"):
                continue
            year = single_year(row["year_of_study"])
            if year is not None and year > published:
                counts["field_year_after_publication"] += 1
                continue
            doi = row["DOI"].casefold().strip()
            study = row["unique_study_number"]
            publication = doi if doi.startswith("10.") else "study:" + study
            effect = float(row["PL_Effect_Size"])
            if not isfinite(effect):
                raise ValueError("Undefined published effect for " + number)
            cases.append(Case(number, study, publication, published, species, row["population"],
                              coordinate(row["Latitude"], 90), coordinate(row["Longitude"], 180),
                              year, endpoint, level, row["Additional_Treatment_Information"], effect, corrected))
    counts["protocol_and_publication_eligible"] = len(cases)
    counts["eligible_with_explicit_site_and_year"] = sum(c.can_repeat() for c in cases)
    counts["source_flag_disagreements"] = len(flag_audit)
    return cases, dict(counts), flag_audit


def choose_pairs(cases, panel):
    observations = defaultdict(lambda: defaultdict(list))
    for case in cases:
        if case.can_repeat() and (panel != "whole_plant" or case.level == "whole_plant"):
            observations[case.key(exact=panel == "exact_notes")][case.field_year].append(case)
    chosen = []
    for years in observations.values():
        consecutive = [(years[y - 1][0], years[y][0]) for y in sorted(years)
                       if len(years[y]) == 1 and len(years.get(y - 1, ())) == 1]
        chosen.extend(consecutive if panel == "all_consecutive" else consecutive[-1:])
    return sorted(chosen, key=lambda pair: (pair[1].study, pair[1].number))


def history_reference(target, cases):
    by_publication = defaultdict(list)
    for case in cases:
        if (case.published < target.field_year and case.species != target.species
                and case.publication != target.publication and case.study != target.study):
            by_publication[case.publication].append(case.effect)
    if len(by_publication) < 3:
        return None, len(by_publication)
    return median(median(e) for e in by_publication.values()), len(by_publication)


def spatial_reference(target, cases):
    locations = defaultdict(list)
    for case in cases:
        if (case.study == target.study and case.species == target.species
                and case.can_repeat() and case.field_year == target.field_year
                and case.population != target.population
                and (case.latitude, case.longitude) != (target.latitude, target.longitude)):
            locations[case.population].append(case.effect)
    value = median(median(e) for e in locations.values()) if locations else None
    return value, len(locations)


def forecasts(cases, panel):
    pairs = choose_pairs(cases, panel)
    all_zeros = panel == "include_zero_corrected"
    pools = defaultdict(list)
    for case in cases:
        if all_zeros or not case.corrected:
            pools[case.endpoint, case.level].append(case)
    flow = {"chosen_pairs": len(pairs), "zero_corrected_pair": 0, "insufficient_history": 0}
    result = []
    for earlier, target in pairs:
        if not all_zeros and (earlier.corrected or target.corrected):
            flow["zero_corrected_pair"] += 1
            continue
        pool = pools[target.endpoint, target.level]
        historical, n = history_reference(target, pool)
        if historical is None:
            flow["insufficient_history"] += 1
            continue
        spatial, sites = spatial_reference(target, pool)
        result.append({
            "panel": panel, "previous_id": earlier.number, "target_id": target.number,
            "study": target.study, "publication": target.publication, "species": target.species,
            "population": target.population, "field_year": target.field_year,
            "endpoint": target.endpoint, "level": target.level, "previous_note": earlier.note,
            "target_note": target.note, "previous_corrected": earlier.corrected,
            "target_corrected": target.corrected, "historical_publications": n,
            "observed": target.effect, "local": earlier.effect, "historical": historical,
            "midpoint": (earlier.effect + historical) / 2, "zero": 0.0,
            "other_populations": sites, "contemporaneous": spatial})
    flow["supported_pairs"] = len(result)
    return result, flow


def publication_errors(rows, methods):
    pubs = defaultdict(list)
    for row in rows:
        pubs[row["publication"]].append(row)
    return {pub: {method: mean(abs(r["observed"] - r[method]) for r in group)
                  for method in methods} for pub, group in sorted(pubs.items())}


def cluster_contrast(pubs, first, second):
    delta = np.asarray([p[first] - p[second] for p in pubs.values()])
    info = {"difference": float(delta.mean())}
    if len(pubs) >= 2:
        rng = np.random.default_rng(SEED)
        draws = rng.choice(delta, (10000, len(delta)), replace=True).mean(axis=1)
        info["paired_publication_bootstrap_95"] = np.quantile(draws, [0.025, 0.975]).tolist()
        deletion = (delta.sum() - delta) / (len(delta) - 1)
        info["leave_publication_out_range"] = [float(deletion.min()), float(deletion.max())]
    return info


def summarize(rows, methods=METHODS):
    if not rows:
        return {"pairs": 0, "publications": 0}
    pubs = publication_errors(rows, methods)
    by_pub = {m: mean(p[m] for p in pubs.values()) for m in methods}
    info = {"pairs": len(rows), "publications": len(pubs), "taxa": len({r["species"] for r in rows}),
            "field_year_range": [min(r["field_year"] for r in rows), max(r["field_year"] for r in rows)],
            "history_publications_range": [min(r["historical_publications"] for r in rows),
                                           max(r["historical_publications"] for r in rows)],
            "endpoints": dict(sorted(Counter(r["endpoint"] for r in rows).items())),
            "application_levels": dict(sorted(Counter(r["level"] for r in rows).items())),
            "study_balanced_mae": by_pub,
            "series_row_mae": {m: mean(abs(r["observed"] - r[m]) for r in rows) for m in methods}}
    contrast = cluster_contrast(pubs, "local", "historical")
    info["local_minus_historical"] = contrast.pop("difference")
    info.update(contrast)
    return info


SITE_FIELDS = ("study", "publication", "species", "field_year", "endpoint", "level",
               "population", "matched_strata", "target_ids", "other_populations",
               "donor_target_ids", "observed", "local", "other_previous", "other_current")


def paired_sites(rows, cases):
    by_id = {c.number: c for c in cases}
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        group = tuple(row[k] for k in ("study", "publication", "species", "field_year", "endpoint", "level"))
        groups[group][row["population"]].append(row)
    matched = []
    for group, populations in sorted(groups.items()):
        summaries = {}
        for pop, members in populations.items():
            coords = {(by_id[r["target_id"]].latitude, by_id[r["target_id"]].longitude) for r in members}
            if len(coords) == 1:
                summaries[pop] = {"coords": coords.pop(), "n": len(members),
                                  "ids": sorted(r["target_id"] for r in members),
                                  "local": median(r["local"] for r in members),
                                  "observed": median(r["observed"] for r in members)}
        for pop, focal in sorted(summaries.items()):
            donors = [d for pid, d in summaries.items() if pid != pop
                      and d["coords"] != focal["coords"] and d["n"] == focal["n"]]
            if not donors:
                continue
            row = dict(zip(SITE_FIELDS[:6], group))
            row.update(population=pop, matched_strata=focal["n"], target_ids="|".join(focal["ids"]),
                       other_populations=len(donors),
                       donor_target_ids="|".join(sorted(i for d in donors for i in d["ids"])),
                       observed=focal["observed"], local=focal["local"],
                       other_previous=median(d["local"] for d in donors),
                       other_current=median(d["observed"] for d in donors))
            matched.append(row)
    return matched


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as sink:
        writer = csv.DictWriter(sink, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(source, out_dir):
    cases, frame, flag_audit = read_cases(source)
    report = {"records": frame, "panels": {}}
    output = []
    for panel in PANELS:
        rows, flow = forecasts(cases, panel)
        output.extend(rows)
        report["panels"][panel] = {"flow": flow, **summarize(rows)}
        if panel == "primary":
            other = [r for r in rows if r["contemporaneous"] is not None]
            report["contemporaneous_subset"] = summarize(other, (*METHODS, "contemporaneous"))
            sites = paired_sites(rows, cases)
            methods = ("local", "other_previous", "other_current")
            pubs = publication_errors(sites, methods)
            diagnostic = {"site_targets": len(sites), "publications": len(pubs)}
            if pubs:
                diagnostic["study_balanced_mae"] = {m: mean(p[m] for p in pubs.values()) for m in methods}
                diagnostic["local_minus_other_previous"] = cluster_contrast(pubs, "local", "other_previous")
                diagnostic["local_minus_other_current"] = cluster_contrast(pubs, "local", "other_current")
            report["additional_paired_site_diagnostic"] = diagnostic
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")
    if not output:
        raise ValueError("No evaluable forecast in the archived panels")
    write_csv(out_dir / "forecasts.csv", output, list(output[0]))
    write_csv(out_dir / "site-comparisons.csv", sites, SITE_FIELDS)
    write_csv(out_dir / "zero-flag-audit.csv", flag_audit, AUDIT_FIELDS)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE / "field-cases.csv.gz")
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.out_dir)["panels"]["primary"], indent=2))
