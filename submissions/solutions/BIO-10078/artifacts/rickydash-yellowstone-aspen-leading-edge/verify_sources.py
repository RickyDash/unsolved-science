"""Reconstruct Dryad release 12 from public release 7 and verify both publisher hashes."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

OLD = "f4b5283ffa2ca613ac3b0155058e7c47ec104b610c88d8a7573f1f3b511feb6c"
NEW = "011172b52b1bbb340d7647387a39bfefc76cdf64654c91f26ffe05ab5857ea02"


def read_bytes(path):
    data = path.read_bytes()
    return gzip.decompress(data) if path.suffix==".gz" else data


def check(v7,v12):
    old,new = read_bytes(v7),read_bytes(v12)
    if hashlib.sha256(old).hexdigest()!=OLD or hashlib.sha256(new).hexdigest()!=NEW:
        raise ValueError("Dryad file hash mismatch")
    if old.count(b",0,,,Random")!=169 or old.replace(b",0,,,Random",b",0,NA,NA,Random")!=new:
        raise ValueError("Unexpected change between data releases")
    return {"release7_bytes":len(old),"release12_bytes":len(new),"stemless_records_recoded":169}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release7",type=Path)
    parser.add_argument("release12",type=Path)
    args=parser.parse_args()
    print(json.dumps(check(args.release7,args.release12),indent=2))
