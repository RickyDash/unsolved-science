"""Retrieve only the selected public COPS ZIP members and verify their hashes."""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def catalog():
    with (HERE / "catalog.csv").open() as handle:
        return list(csv.DictReader(handle))


def cache_bytes(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(data)
            handle.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


class RangeStream(io.RawIOBase):
    """A seekable view with a cached ZIP directory and an explicitly prefetched member range."""

    def __init__(self, row, cache):
        self.url = row["url"]
        self.size = int(row["bytes"])
        self.position = 0
        self.chunk = (0, b"")
        tail_start = max(0, self.size - 131072)
        index = cache / "index" / (row["archive"] + ".tail")
        index.parent.mkdir(parents=True, exist_ok=True)
        if not index.exists() or index.stat().st_size != self.size - tail_start:
            cache_bytes(index, self.fetch(tail_start, self.size))
        self.tail = (tail_start, index.read_bytes())
        if len(self.tail[1]) != self.size - tail_start:
            raise ValueError("Truncated ZIP directory cache")

    def fetch(self, start, end):
        for attempt in range(4):
            try:
                req = Request(
                    self.url,
                    headers={
                        "Range": f"bytes={start}-{end - 1}",
                        "Accept-Encoding": "identity",
                        "User-Agent": "COPS-data-validation/1.0",
                    },
                )
                with urlopen(req, timeout=55) as response:
                    expected = f"bytes {start}-{end - 1}/{self.size}"
                    if response.status != 206 or response.getheader("Content-Range") != expected:
                        raise ValueError("The source did not return the requested ZIP byte range")
                    block = response.read(end - start + 1)
                    if len(block) != end - start:
                        raise ValueError("Incomplete ZIP byte range")
                    self.url = response.geturl()
                    return block
            except (HTTPError, URLError, TimeoutError) as error:
                if attempt == 3:
                    raise RuntimeError(
                        f"Public archive read failed at offset {start}: "
                        f"{type(error).__name__} {getattr(error, 'code', '')}"
                    ) from None
                time.sleep(2**attempt)

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        base = (0, self.position, self.size)[whence]
        self.position = max(0, base + offset)
        return self.position

    def read(self, n=-1):
        first = self.position
        last = self.size if n < 0 else min(self.size, first + n)
        if first >= last:
            return b""
        for begin, data in (self.chunk, self.tail):
            if begin <= first and last <= begin + len(data):
                self.position = last
                return data[first - begin : last - begin]
        data = self.fetch(first, last)
        self.position = last
        return data


def is_clinical(name):
    return (
        Path(name).name.lower().endswith(("_updrs_off.csv", "_updrs_on.csv", "_symptomdiary.csv"))
    )


def contents(row, cache, expected=None, extra_names=()):
    """Check the full directory for every clinical CSV, then read only named members."""
    subject = Path(row["archive"]).stem
    dest = cache / subject
    dest.mkdir(parents=True, exist_ok=True)
    stream = RangeStream(row, cache)
    with ZipFile(stream) as archive:
        ordered = sorted(archive.infolist(), key=lambda f: f.header_offset)
        ends = {
            f.filename: nxt
            for f, nxt in zip(ordered, [a.header_offset for a in ordered[1:]] + [archive.start_dir])
        }
        requested = set(extra_names)
        clinical = {Path(i.filename).name for i in ordered if is_clinical(i.filename)}
        if expected is not None:
            if {n for n in expected if is_clinical(n)} != clinical:
                raise ValueError(f"Clinical member listing changed in {subject}")
            requested.update(expected)
        requested.update(clinical)
        members = {Path(i.filename).name: i for i in ordered if Path(i.filename).name in requested}
        if set(members) != requested:
            raise ValueError(f"Requested member missing from {subject}")
        hashes = {
            name: sha256((dest / name).read_bytes()).hexdigest()
            for name in members
            if (dest / name).exists()
        }
        needed = [
            entry
            for name, entry in members.items()
            if name not in hashes or (expected is not None and hashes[name] != expected[name])
        ]
        # Read neighboring members together. No unneeded full participant ZIP is downloaded.
        chunks = []
        for i in needed:
            if (
                not chunks
                or i.header_offset - ends[chunks[-1][-1].filename] > 32768
                or ends[i.filename] - chunks[-1][0].header_offset > 16_000_000
            ):
                chunks.append([])
            chunks[-1].append(i)
        for chunk in chunks:
            begin = chunk[0].header_offset
            stream.chunk = (begin, stream.fetch(begin, ends[chunk[-1].filename]))
            for i in chunk:
                target = dest / Path(i.filename).name
                data = archive.read(i)  # zipfile also verifies the outer member's CRC32.
                digest = sha256(data).hexdigest()
                if expected is not None and digest != expected[target.name]:
                    raise ValueError(f"Uncompressed member checksum mismatch in {subject}")
                cache_bytes(target, data)
                hashes[target.name] = digest
        if expected is not None and hashes != expected:
            raise ValueError(f"Uncompressed member checksum mismatch in {subject}")
        return subject, hashes


def fetch_pinned(cache, workers=3):
    expected = json.loads((HERE / "members.json").read_text())
    rows = catalog()
    with ThreadPoolExecutor(workers) as pool:
        completed = list(
            pool.map(lambda row: contents(row, cache, expected[Path(row["archive"]).stem]), rows)
        )
    print(
        f"Checked {sum(len(files) for _, files in completed)} members across {len(rows)} versioned archives."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    fetch_pinned(args.cache, args.workers)
