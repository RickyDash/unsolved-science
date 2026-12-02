"""Load versioned UCI numerical releases without extracting patient files to disk."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import libarchive

FILES = {
    "home.zip": ("https://archive.ics.uci.edu/static/public/189/parkinsons+telemonitoring.zip",
                 "2f82bb0ef96fa7d8d7edf4d97b89173e07c2cca7723440a64bc38918a83345df"),
    "istanbul.zip": ("https://archive.ics.uci.edu/static/public/301/parkinson+speech+dataset+with+multiple+types+of+sound+recordings.zip",
                     "b302169d7c773f6001832e8eaf6fb5c0226bb877a9790dfa8eb0252ec4a83075"),
    "tsanas.pdf": ("https://www.nature.com/articles/npre.2009.3920.1.pdf",
                   "ae668a76dbb6a389728ce9204dedfb7fde7bb08c30fb30e0b3c9494420b67526"),
}
TAB_HASHES = {"train_data.txt": "eb1cec4315f2b35b89aed015ee867eefa60d7b71aa333fb694b377f54137b84c",
              "test_data.txt": "bd358e986f4fdef4d0d8486cce2c6a24157a1bcd27195de868a86a08f18db015"}


def prepare(cache, fetch=False):
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in FILES.items():
        path = cache / name
        if path.is_file() and sha256(path.read_bytes()).hexdigest() == expected:
            continue
        if not fetch:
            raise ValueError(f"Missing or incorrect input {name}. Use --fetch.")
        with urlopen(url, timeout=45) as response:
            data = response.read()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected source checksum for {name}")
        path.write_bytes(data)
    with ZipFile(cache / "home.zip") as z:
        home = z.read("parkinsons_updrs.data")
    with ZipFile(cache / "istanbul.zip") as z:
        rar = z.read("Parkinson_Multiple_Sound_Recording.rar")
    with libarchive.memory_reader(rar) as archive:
        tables = {entry.pathname: b"".join(entry.get_blocks()) for entry in archive}
    if {name: sha256(data).hexdigest() for name, data in tables.items()} != TAB_HASHES:
        raise ValueError("Istanbul inner source files differ from the audited versions")
    return home, tables
