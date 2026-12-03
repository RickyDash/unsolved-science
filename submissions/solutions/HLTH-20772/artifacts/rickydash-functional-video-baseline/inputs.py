"""Load the immutable public thesis and write aggregate JSON at fixed display precision."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

def thesis_bytes(local=None):
    source = json.loads(Path(__file__).with_name("sources.json").read_text())["thesis"]
    if local is None:
        request = Request(source["url"], headers={"User-Agent": "FunctionalHandUseCheck/1.0"})
        with urlopen(request, timeout=75) as response:
            content = response.read()
    else:
        content = Path(local).read_bytes()
    if hashlib.sha256(content).hexdigest() != source["sha256"]:
        raise ValueError("Unexpected thesis version. See sources.json.")
    return content

def write_aggregates(path, result):
    def normalize(x):
        if isinstance(x, dict):
            return {str(k): normalize(v) for k,v in x.items()}
        if isinstance(x, (list, tuple)):
            return [normalize(v) for v in x]
        if isinstance(x, float):
            return round(float(x), 8)
        return x
    Path(path).write_text(json.dumps(normalize(result), indent=2) + "\n")
