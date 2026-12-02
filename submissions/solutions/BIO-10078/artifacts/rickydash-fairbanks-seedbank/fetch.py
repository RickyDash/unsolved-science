"""Fetch the two published Fairbanks PDFs and check their exact file versions."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://accs.uaa.alaska.edu/wp-content/uploads/"
FILES = {
    "alaska19.pdf": (
        "Seed_Viability_and_Dormancy_17_Weed_Species_19_Years.pdf",
        "5623c1f5e1483beb73f12e0b62e3eecec89b04cafd60325558193576c9c8d866",
    ),
    "alaska24.pdf": (
        "Variation_in_Seed_Viability_and_Dormancy_of_17_Weed_Species_24_Years.pdf",
        "8fd62a1f32ffecb287f7c35bb8b73f3aaf492de3e47ab8870f94865c9ba198f4",
    ),
}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    for name, (remote, digest) in FILES.items():
        with urlopen(
            Request(BASE + remote, headers={"User-Agent": "Fairbanks-field-reproduction"}), timeout=45
        ) as response:
            data = response.read()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Public source hash differs for {name}")
        (out / name).write_bytes(data)
        print(name, len(data), digest)


if __name__ == "__main__":
    main()
