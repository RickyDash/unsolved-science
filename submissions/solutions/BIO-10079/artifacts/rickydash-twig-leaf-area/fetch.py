"""Fetch public sources and verify the pinned bytes or the numerical table content."""
import argparse
import hashlib
import io
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


def published_australian_table(raw):
    import pandas as pd

    tables = pd.read_html(io.BytesIO(raw))
    if len(tables) != 1:
        raise ValueError("Expected one publisher table")
    data = tables[0]
    data.columns = [" ".join(c.split()) for c in data.columns]
    columns = ["Site", "Species", "Family", "Twig cross-sectional area (mm2)", "Leaf area (mm2)"]
    table = data[columns].copy()
    table.columns = ["site", "taxon", "family", "twig_mm2", "leaf_mm2"]
    table["taxon"] = table["taxon"].str.split().str.join(" ")
    if len(table) != 58 or table.duplicated(["site", "taxon"]).any():
        raise ValueError("Australian Table 2 has changed")
    return table.to_csv(index=False, lineterminator="\n", float_format="%.1f").encode()


class SlopeCaption(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fits = []

    def handle_data(self, text):
        if "Individual leaf area versus twig area" in text:
            self.fits.extend(re.findall(r"common slope of (\d+\.\d+)\s*\(95% CIs ([\d.]+)[–-]([\d.]+)\)", text))


def australian_exponent(raw):
    parser = SlopeCaption()
    parser.feed(raw.decode("utf-8"))
    if len(set(parser.fits)) != 1:
        raise ValueError("Cannot identify the individual-area coefficient in Figure 2c")
    slope, low, high = parser.fits[0]
    return f"slope,ci_low,ci_high\n{slope},{low},{high}\n".encode()


TRANSFORMS = {"numerical_table": published_australian_table, "slope_caption": australian_exponent}


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    sources = json.loads(Path(__file__).with_name("sources.json").read_text())
    for item in sources:
        target = folder / item["name"]
        if target.exists():
            data = target.read_bytes()
        else:
            request = Request(item["url"], headers={"User-Agent": "Plant ecology source verification/1.0"})
            with urlopen(request, timeout=60) as response:
                data = response.read()
            if item.get("transform"):
                data = TRANSFORMS[item["transform"]](data)
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Source version differs for {target.name}")
        if not target.exists():
            target.write_bytes(data)
        print(target.name, item["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    fetch(parser.parse_args().destination)
