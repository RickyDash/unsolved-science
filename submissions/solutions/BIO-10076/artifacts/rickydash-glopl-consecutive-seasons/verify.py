"""Independently rebuild held-out predictions from GloPL's underlying arm means."""
import argparse
from pathlib import Path
import json
import re
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
GROUP = ["study", "species", "population", "lat", "lon", "endpoint", "level", "annotation"]
METHODS = ("local", "historical", "midpoint", "zero")


def close(a, b):
    np.testing.assert_allclose(a, b, atol=1e-10, rtol=0)


def read_raw(path):
    raw = pd.read_csv(path, encoding="latin1", dtype=str, keep_default_na=False)
    raw = raw.set_index("unique_number", verify_integrity=True)
    field = pd.DataFrame(index=raw.index)
    field["effect"] = np.nan
    field["endpoint"] = ""
    field["arm"] = ""
    field["corrected"] = False
    # Endpoint priority and arm priority are specified in the authors' R code.
    for endpoint in ("SPP", "SPFL", "SPFR", "FS", "SO"):
        natural = pd.to_numeric(raw["Natural_X_" + endpoint], errors="coerce")
        for arm in ("Sup", "Bagout"):
            hand = pd.to_numeric(raw[arm + "_X_" + endpoint], errors="coerce")
            take = field["effect"].isna() & natural.ge(0) & hand.ge(0)
            observed_zero = (natural[take] == 0) | (hand[take] == 0)
            c = observed_zero * 0.5
            field.loc[take, "effect"] = np.log((hand[take] + c) / (natural[take] + c))
            field.loc[take, "endpoint"] = endpoint
            field.loc[take, "arm"] = arm
            field.loc[take, "corrected"] = observed_zero
    if field["effect"].isna().any():
        raise ValueError("Some raw cases have no paired arm means")
    field["study"] = raw["unique_study_number"]
    doi = raw["DOI"].str.strip().str.lower()
    field["pub"] = doi.where(doi.str.startswith("10."), "study:" + field["study"])
    field["species"] = raw["Species_accepted_names"]
    field["population"] = raw["population"]
    field["lat"] = pd.to_numeric(raw["Latitude"], errors="coerce")
    field["lon"] = pd.to_numeric(raw["Longitude"], errors="coerce")
    field["level"] = raw["Level_of_Supplementation"].replace({"partialplant": "partial_plant"})
    field["note"] = raw["Additional_Treatment_Information"]
    field["pubyear"] = pd.to_numeric(raw["Year"].where(raw["Year"].str.fullmatch(r"(?:19|20)\d{2}")))
    field["year"] = pd.to_numeric(raw["year_of_study"].where(raw["year_of_study"].str.fullmatch(r"(?:19|20)\d{2}")))
    valid = (raw["Included_Bennett_et_al_meta_analysis"].eq("yes") & field["arm"].eq("Sup")
             & raw["Emasculated_treatment"].eq("no") & field["pubyear"].notna()
             & field["year"].le(field["pubyear"]).where(field["year"].notna(), True)
             & ~field["species"].isin(["NA", ""]) & ~field["level"].isin(["NA", ""]))
    return field, field.loc[valid].copy()


def check_source(field, path, destination):
    processed = pd.read_csv(path, encoding="latin1", dtype=str, keep_default_na=False).set_index("unique_number", verify_integrity=True)
    if set(processed.index) != set(field.index):
        raise ValueError("Source case identifiers differ")
    processed = processed.loc[field.index]
    if not (len(processed) == len(field) and field.index.is_unique
            and (processed["PL_Effect_Size_Type1"] == field["endpoint"]).all()
            and (processed["PL_Effect_Size_Type2"] == field["arm"]).all()):
        raise ValueError("Mismatch between the original arm data and the processed GloPL metadata")
    close(processed["PL_Effect_Size"].astype(float), field["effect"])
    differences = field.loc[(processed["Constant_added"] == "TRUE") != field["corrected"]]
    audit = pd.read_csv(destination / "zero-flag-audit.csv", dtype=str).set_index("case_id")
    if set(differences.index) != set(audit.index):
        raise ValueError("Reported zero-arm flag discrepancies differ")
    for number in differences.index:
        r = processed.loc[number]
        d = audit.loc[number]
        close(float(d["hand_mean"]), float(r[r["PL_Effect_Size_Type2"] + "_X_" + r["PL_Effect_Size_Type1"]]))
        close(float(d["natural_mean"]), float(r["Natural_X_" + r["PL_Effect_Size_Type1"]]))
        close(float(d["published_log_response"]), field.loc[number, "effect"])
        if d["published_flag"] != r["Constant_added"] or (d["zero_in_either_arm"] == "True") != field.loc[number, "corrected"]:
            raise ValueError("Reported correction flag differs for " + number)


def note_without_year(note, year):
    # Tokenize independently, preserving any numerals other than the field year.
    text = re.sub(r"(?<![0-9])" + str(int(year)) + r"(?![0-9])", " ", note.casefold())
    return " ".join(re.findall(r"[^\W_]+", text))


def candidate_pairs(records, panel):
    valid = (records["year"].notna() & records["population"].str.fullmatch(r"[0-9]+")
             & records["lat"].abs().le(90) & records["lon"].abs().le(180))
    if panel == "whole_plant":
        valid &= records["level"].eq("whole_plant")
    sites = records.loc[valid].reset_index()
    sites["annotation"] = sites["note"] if panel == "exact_notes" else [
        note_without_year(n, y) for n, y in zip(sites["note"], sites["year"])
    ]
    sites = sites.loc[~sites.duplicated(GROUP + ["year"], keep=False)]
    older = sites[GROUP + ["year", "unique_number"]].rename(columns={"unique_number": "previous"})
    older["year"] += 1
    pairs = sites.merge(older, on=GROUP + ["year"], validate="one_to_one")
    if panel != "all_consecutive":
        pairs = pairs.sort_values("year").drop_duplicates(GROUP, keep="last")
    return pairs


def bootstrap(paired, first, second, expected):
    values = (paired[first] - paired[second]).to_numpy()
    close(values.mean(), expected["difference"])
    if len(values) >= 2:
        indices = np.random.default_rng(10076).integers(len(values), size=(10000, len(values)))
        simulated = np.average(values[indices], axis=1)
        close(np.percentile(simulated, [2.5, 97.5]), expected["paired_publication_bootstrap_95"])
        omit = [np.mean(np.delete(values, i)) for i in range(len(values))]
        close([min(omit), max(omit)], expected["leave_publication_out_range"])


def observed_errors(frame, methods):
    errors = frame[list(methods)].rsub(frame["observed"], axis=0).abs()
    return errors.groupby(frame["publication"]).mean()


def verify_panel(records, saved, report, panel):
    targets = candidate_pairs(records, panel)
    with_zeros = panel == "include_zero_corrected"
    pool = records if with_zeros else records.loc[~records["corrected"]]
    supported = []
    skipped_zero = 0
    skipped_history = 0
    for row in targets.itertuples():
        prev = records.loc[row.previous]
        if not with_zeros and (prev.corrected or row.corrected):
            skipped_zero += 1
            continue
        protocol = pool.loc[(pool["endpoint"] == row.endpoint) & (pool["level"] == row.level)]
        eligible = protocol.loc[(protocol["pubyear"] < row.year) & (protocol["pub"] != row.pub)
                                & (protocol["study"] != row.study) & (protocol["species"] != row.species)]
        historical = eligible.groupby("pub")["effect"].median()
        if len(historical) < 3:
            skipped_history += 1
            continue
        local = prev.effect
        reference = historical.median()
        peers = protocol.loc[(protocol["year"] == row.year) & (protocol["study"] == row.study)
                             & (protocol["species"] == row.species) & protocol["population"].str.fullmatch(r"[0-9]+")
                             & (protocol["population"] != row.population) & protocol["lat"].abs().le(90)
                             & protocol["lon"].abs().le(180)
                             & ((protocol["lat"] != row.lat) | (protocol["lon"] != row.lon))]
        other = peers.groupby("population")["effect"].median()
        supported.append(dict(target_id=row.unique_number, previous_id=row.previous, publication=row.pub,
                              observed=row.effect, local=local, historical=reference, midpoint=(local + reference)/2,
                              zero=0., historical_publications=len(historical), contemporaneous=other.median(),
                              other_populations=len(other)))
    rebuilt = pd.DataFrame(supported).sort_values("target_id").reset_index(drop=True)
    actual = saved.loc[saved["panel"] == panel].sort_values("target_id").reset_index(drop=True)
    for key in ("target_id", "previous_id", "publication"):
        if actual[key].tolist() != rebuilt[key].tolist():
            raise ValueError("Reconstructed target pairs differ for " + panel)
    for key in ("observed", *METHODS, "historical_publications", "contemporaneous", "other_populations"):
        close(pd.to_numeric(actual[key]), rebuilt[key])
    expected = report["panels"][panel]
    assert expected["flow"] == dict(chosen_pairs=len(targets), zero_corrected_pair=skipped_zero,
                                    insufficient_history=skipped_history, supported_pairs=len(rebuilt))
    scores = observed_errors(rebuilt, METHODS)
    assert len(scores) == expected["publications"] and len(rebuilt) == expected["pairs"]
    for method in METHODS:
        close(scores[method].mean(), expected["study_balanced_mae"][method])
    bootstrap(scores, "local", "historical",
              {"difference": expected["local_minus_historical"], **expected})
    if panel == "primary":
        subset = rebuilt.dropna(subset=["contemporaneous"])
        spatial = report["contemporaneous_subset"]
        by_paper = observed_errors(subset, (*METHODS, "contemporaneous"))
        assert len(subset) == spatial["pairs"] and len(by_paper) == spatial["publications"]
        for method in (*METHODS, "contemporaneous"):
            close(by_paper[method].mean(), spatial["study_balanced_mae"][method])
    return rebuilt


def verify_sites(primary, records, destination, report):
    # Form population-year cells and match donors using a self-join.
    attrs = records.loc[primary["target_id"], ["study", "species", "year", "endpoint", "level",
                                              "population", "lat", "lon"]].reset_index(drop=True)
    cases = pd.concat([primary, attrs], axis=1)
    block = ["study", "publication", "species", "year", "endpoint", "level"]
    cells = cases.groupby(block + ["population"], as_index=False).agg(
        n=("target_id","size"), target_ids=("target_id", lambda s: "|".join(sorted(s))),
        lat=("lat","first"), lon=("lon","first"), nl=("lat","nunique"), no=("lon","nunique"),
        observed=("observed","median"), local=("local","median"))
    cells = cells.loc[(cells["nl"] == 1) & (cells["no"] == 1)]
    joint = cells.merge(cells, on=block + ["n"], suffixes=("", "_peer"))
    joint = joint.loc[(joint["population"] != joint["population_peer"])
                      & ((joint["lat"] != joint["lat_peer"]) | (joint["lon"] != joint["lon_peer"]))]
    by_target = joint.groupby(["publication", "target_ids"]).agg(
        observed=("observed","first"), local=("local","first"), other_previous=("local_peer","median"),
        other_current=("observed_peer","median"), other_populations=("population_peer","size"),
        donor_target_ids=("target_ids_peer", lambda v: "|".join(sorted(i for x in v for i in x.split("|"))))
    ).reset_index().sort_values("target_ids").reset_index(drop=True)
    expected = pd.read_csv(destination / "site-comparisons.csv", dtype=str).sort_values("target_ids").reset_index(drop=True)
    for key in ("target_ids", "publication", "donor_target_ids"):
        if by_target[key].tolist() != expected[key].tolist():
            raise ValueError("Paired-site row or donor identity differs")
    for key in ("observed", "local", "other_previous", "other_current", "other_populations"):
        close(by_target[key], expected[key].astype(float))
    overview = report["additional_paired_site_diagnostic"]
    methods = ("local", "other_previous", "other_current")
    scores = observed_errors(by_target, methods)
    for method in methods:
        close(scores[method].mean(), overview["study_balanced_mae"][method])
    for method in methods[1:]:
        bootstrap(scores, "local", method, overview["local_minus_" + method])
    return len(by_target)


def verify(raw, processed, destination):
    field, records = read_raw(raw)
    check_source(field, processed, destination)
    saved = pd.read_csv(destination / "forecasts.csv", dtype=str, keep_default_na=False)
    report = json.loads((destination / "results.json").read_text())
    assert report["records"]["source_records"] == len(field)
    assert report["records"]["source_zero_arm_cases"] == int(field["corrected"].sum())
    assert report["records"]["protocol_and_publication_eligible"] == len(records)
    primary = None
    for panel in report["panels"]:
        rebuilt = verify_panel(records, saved, report, panel)
        if panel == "primary":
            primary = rebuilt
    sites = verify_sites(primary, records, destination, report)
    print(f"Rebuilt {len(field)} arm-level contrasts, {len(saved)} panel-specific forecasts and {sites} paired-site targets.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", type=Path, default=HERE / "original-arm-means.csv.gz")
    cli.add_argument("--processed", type=Path, default=HERE / "field-cases.csv.gz")
    cli.add_argument("--expected", type=Path, default=HERE)
    args = cli.parse_args()
    verify(args.raw, args.processed, args.expected)
