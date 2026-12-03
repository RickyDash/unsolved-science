"""Read checksum-pinned metadata and byte ranges from the released OpenNeuro recordings."""

from hashlib import sha256
from http.client import IncompleteRead
from io import BytesIO
import json
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

import numpy as np
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
PAGE = 8192
MAT_DTYPES = {
    1: "i1",
    2: "u1",
    3: "<i2",
    4: "<u2",
    5: "<i4",
    6: "<u4",
    7: "<f4",
    9: "<f8",
    12: "<i8",
    13: "<u8",
    16: "u1",
    17: "<u2",
    18: "<u4",
}


def atomic_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        temp.write_bytes(data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def fetch(source, start=None, count=None):
    headers = {"Accept-Encoding": "identity", "User-Agent": "OpenSleepMeasurement/1.0"}
    if start is not None:
        headers["Range"] = f"bytes={start}-{start + count - 1}"
    expected_size = source["bytes"] if start is None else count
    url = source["url"]
    parts = urlsplit(url)
    version = parse_qs(parts.query).get("versionId", [None])[0]
    urls = [url]
    if parts.netloc == "s3.amazonaws.com" and parts.path.startswith("/openneuro.org/"):
        urls += [
            url.replace("s3.amazonaws.com/", "s3.us-east-1.amazonaws.com/", 1),
            url.replace(
                "s3.amazonaws.com/openneuro.org/", "openneuro.org.s3.amazonaws.com/", 1
            ),
        ]
    elif parts.netloc == "raw.githubusercontent.com" and parts.path.startswith(
        "/OpenNeuroDatasets/"
    ):
        _, _, dataset, _, path = parts.path.split("/", 4)
        # Only metadata uses this mirror. Store.metadata verifies its full SHA-256.
        urls.append(f"https://s3.amazonaws.com/openneuro.org/{dataset}/{path}")
    for attempt in range(6):
        try:
            with urlopen(
                Request(urls[attempt % len(urls)], headers=headers), timeout=45
            ) as response:
                if version and response.getheader("x-amz-version-id") != version:
                    raise ValueError("OpenNeuro returned a different object version")
                if start is not None:
                    wanted = f"bytes {start}-{start + count - 1}/{source['bytes']}"
                    if (
                        response.status != 206
                        or response.getheader("Content-Range") != wanted
                    ):
                        raise ValueError("OpenNeuro returned an unexpected byte range")
                data = response.read(expected_size + 1)
                if len(data) < expected_size:
                    raise IncompleteRead(data, expected_size - len(data))
                if len(data) > expected_size:
                    raise ValueError("Source response exceeds requested byte count")
                return data
        except (URLError, TimeoutError, ConnectionError, IncompleteRead) as exc:
            if attempt == 5 or (
                isinstance(exc, HTTPError)
                and exc.code not in (408, 429, 500, 502, 503, 504)
            ):
                raise
            time.sleep(min(2**attempt, 8))


class Store:
    def __init__(self, cache, expected):
        self.cache = cache
        self.expected = expected
        self.used = {}
        self.meta_used = set()
        self.catalog = json.loads((HERE / "catalog.json").read_text())

    def metadata(self, study, key):
        source = self.catalog[study]["files"][key]
        path = self.cache / "meta" / study / source["path"]
        if path.exists():
            data = path.read_bytes()
            if sha256(data).hexdigest() == source["sha256"]:
                self.meta_used.add((study, key))
                return data
        data = fetch(source)
        if sha256(data).hexdigest() != source["sha256"]:
            raise ValueError("BIDS metadata checksum differs from pinned source")
        atomic_bytes(path, data)
        self.meta_used.add((study, key))
        return data

    def block(self, source, start, count):
        if count <= 0 or start < 0 or start + count > source["bytes"]:
            raise ValueError("Requested data outside source object")
        key = f"{source['sha256']}/{start}-{count}"
        if self.expected is not None and key not in self.expected:
            raise ValueError("Requested range was not recorded in the frozen analysis")
        wanted = None if self.expected is None else self.expected[key]
        path = self.cache / "blocks" / key
        if path.exists():
            data = path.read_bytes()
            digest = sha256(data).hexdigest()
            if len(data) == count and (wanted is None or digest == wanted):
                self.used[key] = digest
                return data
        data = fetch(source, start, count)
        digest = sha256(data).hexdigest()
        if wanted is not None and digest != wanted:
            raise ValueError("Waveform or header range differs from its pinned digest")
        atomic_bytes(path, data)
        self.used[key] = digest
        return data


class ShortWaveform(ValueError):
    """The public object ends inside a matrix advertised by its EEGLAB header."""


class MatHeader:
    """Seek past large MATLAB v5 top-level matrices to read the small EEGLAB fields."""

    def __init__(self, store, source):
        self.store, self.source = store, source
        self.pages = {}

    def read(self, pos, count):
        out = bytearray()
        while len(out) < count:
            page = pos // PAGE * PAGE
            if page not in self.pages:
                self.pages[page] = self.store.block(
                    self.source, page, min(PAGE, self.source["bytes"] - page)
                )
            offset = pos - page
            part = self.pages[page][offset : offset + count - len(out)]
            if not part:
                raise ValueError("Unexpected end of MAT header")
            out.extend(part)
            pos += len(part)
        return bytes(out)

    def tag(self, pos):
        first, length = struct.unpack("<II", self.read(pos, 8))
        if first >> 16:
            return first & 65535, first >> 16, pos + 4, pos + 8
        return first, length, pos + 8, pos + 8 + ((length + 7) // 8) * 8

    def fields(self):
        header = self.read(0, 128)
        if header[126:128] != b"IM":
            raise ValueError("Expected little-endian MATLAB v5 file")
        pos = 128
        fields = {}
        wanted = {"pnts", "srate", "nbchan", "data", "chanlocs"}
        while wanted - fields.keys() and pos < self.source["bytes"]:
            kind, size, _, end = self.tag(pos)
            if kind != 14:
                raise ValueError("Unexpected top-level MAT type")
            _, _, _, dims_pos = self.tag(pos + 8)
            _, dim_bytes, dim_data, name_pos = self.tag(dims_pos)
            dims = struct.unpack(
                "<" + "i" * (dim_bytes // 4), self.read(dim_data, dim_bytes)
            )
            _, name_bytes, name_offset, value_pos = self.tag(name_pos)
            name = self.read(name_offset, name_bytes).decode("ascii")
            if name == "chanlocs":
                if size > 1_000_000:
                    raise ValueError("Unexpected EEGLAB channel metadata size")
                parsed = loadmat(
                    BytesIO(header + self.read(pos, end - pos)),
                    squeeze_me=True,
                    struct_as_record=False,
                )
                fields[name] = [
                    str(x.labels) for x in np.atleast_1d(parsed["chanlocs"])
                ]
            elif name in wanted:
                dtype, n, offset, _ = self.tag(value_pos)
                if name == "data":
                    if offset + n > self.source["bytes"]:
                        raise ShortWaveform(self.source["bytes"], offset + n)
                    fields[name] = (dims, dtype, n, offset)
                    if dims[0] == 1 and n < 2048 and dtype in (3, 4, 16, 17):
                        encoding = "utf-8" if dtype == 16 else "utf-16-le"
                        fields["external_name"] = (
                            self.read(offset, n).decode(encoding).rstrip("\x00")
                        )
                else:
                    fields[name] = float(
                        np.frombuffer(
                            self.read(offset, n), dtype=MAT_DTYPES[dtype]
                        ).item()
                    )
            pos = end
        if wanted - fields.keys():
            raise ValueError("Missing EEGLAB fields")
        return fields


class Recording:
    def __init__(self, store, study, prefix, kind, channels):
        files = store.catalog[study]["files"]
        source = files[prefix + kind + "_eeg.set"]
        self.store = store
        fields = MatHeader(store, source).fields()
        self.fs = int(fields["srate"])
        self.n = int(fields["pnts"])
        self.channels = fields["chanlocs"]
        self.width = len(self.channels)
        listed = [name for name in self.channels if name in channels]
        if (
            listed != channels
            or len(set(listed)) != len(listed)
            or fields["nbchan"] != self.width
            or self.fs != fields["srate"]
        ):
            raise ValueError("EEGLAB and BIDS channel or sample-rate metadata disagree")
        dims, dtype, size, offset = fields["data"]
        if study == "EESM19":
            self.source = files[prefix + "PSG_eeg.fdt"]
            self.dtype = np.dtype("<f4")
            self.offset = 0
            if fields.get("external_name") != Path(self.source["path"]).name:
                raise ValueError("EEGLAB points to a different external waveform")
            if self.source["bytes"] < self.n * self.width * 4:
                prefix_bytes = store.block(self.source, 0, 128)
                if prefix_bytes.startswith((b"PK\x03\x04", b"\x1f\x8b")):
                    raise ValueError("Unexpected archive in place of a float matrix")
                raise ShortWaveform(self.source["bytes"], self.n * self.width * 4)
            if self.source["bytes"] != self.n * self.width * 4:
                raise ValueError("External waveform size inconsistent with its header")
        else:
            self.source = source
            self.dtype = np.dtype(MAT_DTYPES[dtype])
            self.offset = offset
            if (
                tuple(dims) != (self.width, self.n)
                or size != self.n * self.width * self.dtype.itemsize
            ):
                raise ValueError("Embedded waveform shape inconsistent with its header")

    def segment(self, start_sample):
        length = 12 * self.fs
        if start_sample < 0 or start_sample + length > self.n:
            raise ValueError("Scored segment is outside its recording")
        stride = self.width * self.dtype.itemsize
        raw = self.store.block(
            self.source, self.offset + start_sample * stride, length * stride
        )
        return (
            np.frombuffer(raw, dtype=self.dtype)
            .reshape(length, self.width)
            .astype(float)
        )
