"""Fetch pinned monitoring releases from the Tampa Bay Estuary Program."""
import argparse
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen

PIN = "07cd136e0eb562993e1b6cbc5884b6ca3d2f3501"
CSV_PIN = "0e40932586d22f43ee661d073062446c21145c30"
BASE = f"https://raw.githubusercontent.com/tbep-tech/tbeptools/{PIN}/"
FILES = {
    "transect.RData": (BASE+"data/transect.RData","b62aa2b711b55fef37fe168bf9389c028919b17ed2032a61050bd077d95ce659"),
    "trnpts.RData": (BASE+"data/trnpts.RData","d15988c731253936e4bbe0c30d2b8445fe1c664e40dd8e3da78f44638ccaf75e"),
    "epcdata.RData": (BASE+"data/epcdata.RData","2761a6fc67c71bb3496cac04e12c1a67950bb89882101bdf41dec2fdbfe1115a"),
    "stations.RData": (BASE+"data/stations.RData","f356edfc4dbed59827502a130a993e0816a49b795b1dd454f0e56ca5bf579c3d"),
    "targets.RData": (BASE+"data/targets.RData","3363113c8c223964e596e0de062584e49f066df6596b07cb614d5380d98e14b7"),
    "anlz_avedatsite.R": (BASE+"R/anlz_avedatsite.R","4c0c02faf9430412b08a52dff499eafa57d29fd758da909f757b85afacc17d52"),
    "anlz_attainsite.R": (BASE+"R/anlz_attainsite.R","04906af13cf2674f1350c2c5b4e976729ee78a2ea9b51cc21f85d3881fb35b05"),
    "trantab.csv": (f"https://raw.githubusercontent.com/tbep-tech/seagrasstransect/{CSV_PIN}/docs/trantab.csv",
                    "21337647c4db70d910100bfd02cb9deefcfb2bf292a39d514ed326a0480d284a"),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    for name,(url,expected) in FILES.items():
        with urlopen(Request(url,headers={"User-Agent":"Tampa-field-repro/1.0"}),timeout=45) as response:
            data = response.read()
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            raise ValueError(f"{name} checksum changed: {actual}")
        (args.directory/name).write_bytes(data)
        print(name,len(data),actual)
