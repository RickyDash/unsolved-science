"""Read the versioned public workbook, verifying both its length and SHA-256."""
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json


def workbook_bytes(local_source=None):
    spec = json.loads(Path(__file__).with_name("sources.json").read_text())["workbook"]
    if local_source is None:
        # Both URLs identify the same versioned file. A transient server error on
        # Zenodo's files API can leave the public record download accessible.
        for url in (spec["url"], spec["record_download_url"]):
            try:
                request = Request(url, headers={"User-Agent": "ThermometryReplay/1.0"})
                with urlopen(request, timeout=60) as response:
                    data = response.read(spec["bytes"] + 1)
                break
            except (URLError, TimeoutError) as error:
                if url == spec["record_download_url"] or (isinstance(error, HTTPError) and error.code < 500):
                    raise
    else:
        data = Path(local_source).read_bytes()
    if len(data) != spec["bytes"] or sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError("Workbook does not match the recorded Zenodo v3.0 input")
    return data
