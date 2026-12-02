"""Audit biological grouping in checksum-pinned Open Problems fixtures."""
import argparse
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path

import h5py


def read_column(obs, name):
    column = obs[name]
    if isinstance(column, h5py.Group):
        codes = column["codes"][:]
        categories = column["categories"].asstr()[:]
        if (codes < 0).any() or (codes >= len(categories)).any():
            raise ValueError(f"Missing or invalid category in {name}")
        values = categories[codes].tolist()
    else:
        values = column.asstr()[:].tolist()
    if any(value.strip().lower() in {"", "unknown", "na", "nan", "none"} for value in values):
        raise ValueError(f"Missing identifier in {name}")
    return values


def audit(path, expected_hash):
    with path.open("rb") as stream:
        actual_hash = file_digest(stream, "sha256").hexdigest()
    if actual_hash != expected_hash:
        raise ValueError(f"Unexpected SHA-256 for {path}")
    with h5py.File(path, "r") as handle:
        obs = handle["obs"]
        cell_ids = read_column(obs, obs.attrs["_index"])
        columns = {
            key: read_column(obs, key)
            for key in ("batch", "donor_id", "dataset_id", "tissue")
        }
        dataset_url = handle["uns/dataset_url"].asstr()[()]

    if len(set(cell_ids)) != len(cell_ids) or not cell_ids:
        raise ValueError("Expected unique, nonempty cell identifiers")
    for values in columns.values():
        if len(values) != len(cell_ids):
            raise ValueError("Misaligned metadata")
    donors = list(zip(columns["dataset_id"], columns["donor_id"], strict=True))
    fold_sets = {}
    for grouping in ("batch", "tissue"):
        folds = []
        observed = columns[grouping]
        if len(set(observed)) > 1:
            for held_out in sorted(set(observed)):
                train = [i for i, value in enumerate(observed) if value != held_out]
                test = [i for i, value in enumerate(observed) if value == held_out]
                train_donors = {donors[i] for i in train}
                test_donors = {donors[i] for i in test}
                train_studies = {columns["dataset_id"][i] for i in train}
                test_studies = {columns["dataset_id"][i] for i in test}
                train_tissues = {columns["tissue"][i] for i in train}
                folds.append({
                    "held_out": held_out,
                    "reference_cells": len(train),
                    "query_cells": len(test),
                    "reference_donors": len(train_donors),
                    "query_donors": len(test_donors),
                    "shared_donors": len(train_donors & test_donors),
                    "query_cells_with_reference_donor": sum(donors[i] in train_donors for i in test),
                    "shared_source_datasets": sorted(train_studies & test_studies),
                    "tissues_only_in_query": dict(sorted(Counter(
                        columns["tissue"][i] for i in test if columns["tissue"][i] not in train_tissues
                    ).items())),
                })
        fold_sets[grouping] = folds
    return {
        "input_sha256": actual_hash,
        "source_dataset_url": dataset_url,
        "cells": len(cell_ids),
        "batch_donor_counts": [
            [batch, dataset, donor, count]
            for (batch, (dataset, donor)), count in sorted(
                Counter(zip(columns["batch"], donors, strict=True)).items()
            )
        ],
        "batch_holdouts": fold_sets["batch"],
        "tissue_holdouts_positive_control": fold_sets["tissue"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("human", type=Path)
    parser.add_argument("mouse", type=Path)
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name("repro.json").read_text())
    results = {
        name: audit(path, dataset["sha256"])
        for name, path, dataset in zip(
            ("human_immune", "mouse_islet"), (args.human, args.mouse),
            manifest["datasets"], strict=True,
        )
    }
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
