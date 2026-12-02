"""Refit the source mixed model and independently check the participant-bootstrap comparison."""

import argparse
import base64
import hashlib
import io
import json
import subprocess
import warnings
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ZENODO_FILE = "https://zenodo.org/records/24560697/files/counting_time_not_heartbeats.zip?download=1"
GIT_BLOB = "8121110f0eec5f3683f352e50ca3d793dba8ba47"


def inputs(folder):
    archive = (folder / "valencia.zip").read_bytes()
    assert hashlib.sha256(archive).hexdigest() == "dafe3effbf77e3f54bda98fb9e6ec8d36db52d4b145269402c11c1be4455a1f2"
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        prefix = "counting_time_not_heartbeats/"
        wide = pd.read_csv(z.open(prefix + "data/interoception_hct.csv"), dtype={"id": str})
        reported_result = z.read(prefix + "output/results.txt").decode()
    original = (pd.wide_to_long(wide[["id", *[f"{c}_{i}" for c in ("dur", "real", "rep") for i in range(1, 7)]]],
                                stubnames=["dur", "real", "rep"], i="id", j="trial", sep="_")
                .reset_index().dropna(subset=["dur", "real", "rep"]))
    raw = (folder / "aarhus.csv").read_bytes()
    sha = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    assert sha == GIT_BLOB
    optical = pd.read_csv(io.BytesIO(raw))
    optical = optical.loc[optical.Condition == "Count", ["Subject", "Duration", "Counts", "Reported"]].copy()
    optical.columns = ["id", "dur", "real", "rep"]
    return original, optical.dropna(), reported_result


def alternate_fit(df, reference, draws):
    frame = df.copy()
    frame["dur_c"] = frame.dur - 35
    terms = []
    for _, group in frame.groupby("id", sort=True):
        d = group.dur.to_numpy()
        obs = group.real.to_numpy()
        reports = group.rep.to_numpy()
        # Match the primary study's explicitly participant-specific regression on duration.
        excess = obs - np.polyval(np.polyfit(d, obs, 1), d)
        frame.loc[group.index, "excess_real"] = excess
        # Recalculate the numerator and denominator from centered cross-products.
        t, actual, rep = d - np.mean(d), obs - np.mean(obs), reports - np.mean(reports)
        st, sa = t @ t, t @ actual
        terms.append(((actual @ rep) - sa*(t @ rep)/st, (actual @ actual) - sa**2/st))

    model = smf.mixedlm("rep ~ dur_c + excess_real", frame, groups=frame["id"], re_formula="~dur_c")
    # Preserve the source parameterization for its published Wald interval and convergence flag.
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        literal = model.fit()
    frame["random_duration_tens"] = frame.dur_c / 10
    equivalent = smf.mixedlm("rep ~ dur_c + excess_real", frame, groups=frame["id"],
                             re_formula="~random_duration_tens")
    fitted = equivalent.fit(method="lbfgs")
    if not fitted.converged:
        raise ValueError("Scaled random-slope fit did not converge")
    slope = fitted.params["excess_real"]
    assert abs(slope - literal.params["excess_real"]) < 1e-8
    diagnostics = {
        "literal_converged": bool(literal.converged),
        "literal_ci": literal.conf_int().loc["excess_real"].to_numpy(),
        "literal_p": literal.pvalues["excess_real"],
        "scaled_p": fitted.pvalues["excess_real"],
    }
    numer, denom = np.array(terms).T
    expected = reference["slope_reports_per_excess_measured_beat"]
    np.testing.assert_allclose([slope, numer.sum()/denom.sum()], expected, rtol=0, atol=1e-8)
    assert len(terms) == reference["participants"] and len(frame) == reference["trials"]
    assert sorted(frame.dur.unique().tolist()) == reference["durations_seconds"]
    omitted = [(numer.sum()-a)/(denom.sum()-b) for a, b in zip(numer, denom, strict=True)]
    np.testing.assert_allclose([min(omitted), max(omitted)], reference["leave_one_person_out_range"], rtol=0, atol=1e-8)
    np.testing.assert_allclose([denom.max()/denom.sum(), np.sqrt(denom.sum()/len(frame))],
                               [reference["largest_person_fraction_of_excess_beat_ss"],
                                reference["rms_excess_measured_beats_per_trial"]], rtol=0, atol=1e-8)
    n = len(terms)
    resampled = []
    for selected in draws.integers(n, size=(9999, n)):
        multiplicity = np.bincount(selected, minlength=n)
        resampled.append((multiplicity @ numer)/(multiplicity @ denom))
    np.testing.assert_allclose(np.quantile(resampled, [0.025, 0.975]), reference["participant_bootstrap_95"],
                               rtol=0, atol=1e-8)
    return slope, diagnostics, np.array(resampled)


def verify(folder, saved):
    ecg, optical, text = inputs(folder)
    assert saved["seed"] == 24560697 and saved["participant_bootstrap_replicates"] == 9999
    rng = np.random.default_rng(24560697)
    source, diagnostic, b_source = alternate_fit(ecg, saved["valencia_ecg"], rng)
    ci, pval = diagnostic["literal_ci"], diagnostic["literal_p"]
    published = f"b = {source:.2f} [{ci[0]:.2f}, {ci[1]:.2f}], p = {pval:.3f}; 744 trials, 124 participants"
    assert published in text
    external, _, b_external = alternate_fit(optical, saved["aarhus_ppg"], rng)
    np.testing.assert_allclose(external-source, saved["slope_difference_aarhus_minus_valencia"], rtol=0, atol=1e-8)
    np.testing.assert_allclose(np.quantile(b_external-b_source, [0.025, 0.975]),
                               saved["difference_participant_bootstrap_95"], rtol=0, atol=1e-8)
    print(f"Valencia literal convergence={diagnostic['literal_converged']}, p={pval:.5f}; "
          f"scaled random-slope convergence=True, p={diagnostic['scaled_p']:.5f}.")
    print(f"PASS: original article output ({published}), independent mixed-model fits, "
          "participant-bootstrap intervals, influence checks and between-cohort difference.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", type=Path)
    cli.add_argument("result", type=Path)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    if args.fetch:
        args.sources.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-fLsS", "--retry", "2", "--max-time", "60", ZENODO_FILE,
                        "-o", str(args.sources / "valencia.zip")], check=True)
        endpoint = "https://api.github.com/repos/embodied-computation-group/CardioceptionPaper/git/blobs/" + GIT_BLOB
        payload = json.loads(subprocess.check_output(["curl", "-fLsS", "--max-time", "45", endpoint]))
        assert payload["sha"] == GIT_BLOB and payload["encoding"] == "base64"
        (args.sources / "aarhus.csv").write_bytes(base64.b64decode(payload["content"]))
    verify(args.sources, json.loads(args.result.read_text()))
