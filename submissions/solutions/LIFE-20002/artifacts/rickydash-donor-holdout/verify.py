"""Cross-check the group overlap counts by contingency-table subtraction."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import h5py
import numpy as np


def verify(path, fixture):
    with open(path, "rb") as stream:
        assert file_digest(stream, "sha256").hexdigest() == fixture["input_sha256"]
    with h5py.File(path) as handle:
        obs = handle["obs"]
        dataset_codes = obs["dataset_id/codes"][:]
        assert len(np.unique(dataset_codes)) == 1
        assert np.min(dataset_codes) >= 0
        dataset = obs["dataset_id/categories"].asstr()[dataset_codes[0]]
        donor_codes = obs["donor_id/codes"][:]
        assert len(donor_codes) == fixture["cells"]
        assert np.min(donor_codes) >= 0
        for group, result_key in (
            ("batch", "batch_holdouts"), ("tissue", "tissue_holdouts_positive_control")
        ):
            codes = obs[f"{group}/codes"][:]
            names = obs[f"{group}/categories"].asstr()[:]
            assert np.min(codes) >= 0
            table = np.zeros((len(names), donor_codes.max() + 1), dtype=int)
            np.add.at(table, (codes, donor_codes), 1)
            total = table.sum(axis=0)
            expected = {}
            for name, row in zip(names, table, strict=True):
                complement = total - row
                if row.sum() and complement.sum():
                    shared = (row > 0) & (complement > 0)
                    expected[name] = (
                        int(row.sum()), int(complement.sum()),
                        int((row > 0).sum()), int((complement > 0).sum()),
                        int(shared.sum()), int(row[shared].sum()), [dataset],
                    )
            fields = (
                "query_cells", "reference_cells", "query_donors", "reference_donors",
                "shared_donors", "query_cells_with_reference_donor", "shared_source_datasets",
            )
            actual = {
                fold["held_out"]: tuple(fold[field] for field in fields)
                for fold in fixture[result_key]
            }
            assert len(actual) == len(fixture[result_key])
            assert actual == expected, group


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python verify.py immune.h5ad mouse.h5ad")
    results = json.loads(Path(__file__).with_name("results.json").read_text())
    for name, path in zip(("human_immune", "mouse_islet"), sys.argv[1:], strict=True):
        verify(path, results[name])
        print(f"{name}: all overlap counts verified")
