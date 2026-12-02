"""Fetch only the visually reviewed annotation files, headers and source references."""
import hashlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


BASE = "https://physionet.org/files/fantasia/1.0.0/"
SOURCE_FILES = {
    "SHA256SUMS.txt": (BASE + "SHA256SUMS.txt",
                       "2bb7ba43abd719ab0814061976b25117f878f2f19e0b56acf2faf6d04630165f"),
    "RECORDS": (BASE + "RECORDS",
                "ce7bc34a64943347908cc7ef0f4ed6269fced3c1a671103e9920ce8614624a83"),
    "release.ino": ("https://raw.githubusercontent.com/Shaunmac68/PAT-ECG/"
                    "acaf1c89f0ca523059dbcceaa28089ee5df1ba68/Exteroceptive_Training_v2.1_Commented/"
                    "Exteroceptive_Training_v2.1_Commented.ino",
                    "24e27365881898599894f2c461cebb33da7bd1983d34fb8d007511e3b0772931"),
    "later.ino": ("https://raw.githubusercontent.com/Shaunmac68/PAT-ECG/"
                  "c28c52b2ba27022d695acc8bcdae655caf38e0c7/Exteroceptive_Training_ALL_2026/"
                  "Exteroceptive_Training_ALL_2026.ino",
                  "36e307bf23713c20f2b43696a1dd77552a84652ab7e47e571f8787ee46e0469e"),
    "article.xml": ("https://pmc-oa-opendata.s3.amazonaws.com/PMC13627759.1/PMC13627759.1.xml",
                    "36a2b62d31b3be81a46d5f90603df4ddffe029d96b8e842ce94f417eb9922622"),
}


def checked(path, url, expected, fetch):
    if path.exists():
        content = path.read_bytes()
    elif fetch:
        request = urllib.request.Request(url, headers={"User-Agent": "PAT-ECG-timing-validation/1.0"})
        with urllib.request.urlopen(request, timeout=40) as response:
            content = response.read()
    else:
        raise FileNotFoundError(f"Supply {path} or use --fetch")
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"Unexpected source digest for {path.name}")
    if not path.exists():
        path.write_bytes(content)


def sources(directory, fetch):
    directory = Path(directory)
    if fetch:
        directory.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in SOURCE_FILES.items():
        checked(directory / name, url, digest, fetch)
    records = (directory / "RECORDS").read_text().splitlines()
    digest_map = {name: h for h, name in (s.split() for s in
                  (directory / "SHA256SUMS.txt").read_text().splitlines())}
    assert len(set(records)) == len(records) == 40
    files = [name + ending for name in records for ending in (".hea", ".ecg")]

    def verify(name):
        checked(directory / name, BASE + name, digest_map[name], fetch)

    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(verify, files))
    return records
