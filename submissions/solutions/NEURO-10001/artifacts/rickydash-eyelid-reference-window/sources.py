"""Read only numerical eyelid traces, response times, folds and the released weights."""
from dataclasses import dataclass
from hashlib import file_digest
from pathlib import Path
import re
from shutil import copyfileobj
from tempfile import TemporaryFile
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
import torchfile


ARCHIVES = {
    "original": (
        "https://codeload.github.com/QMassoz/mts-drowsiness/zip/1b17171090311f7171d0ac37f9e9081700fb1d07",
        "8496c698e3c22391706c27103b201cfe9a1f2e59574dd9fcf36c96649059e54a",
    ),
    "proxy": (
        "https://codeload.github.com/QMassoz/mts-drowsiness-proxy/zip/825e4ad514c10b1c98a2a805a067db601f2f716e",
        "2c5f056ffc0f294e361b1096dd46970e9992b2044ac430f83b3f69a14acada15",
    ),
}


def archive(cache, name, fetch=False):
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / (name + ".zip")
    url, expected = ARCHIVES[name]
    if fetch and not path.exists():
        from tempfile import NamedTemporaryFile
        request = Request(url, headers={"User-Agent": "functional-measurement-reproduction"})
        with urlopen(request, timeout=120) as response, NamedTemporaryFile(dir=cache, delete=False) as tmp:
            copyfileobj(response, tmp)
        staged = Path(tmp.name)
        with staged.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected:
                staged.unlink()
                raise ValueError(f"Downloaded {name} archive checksum differs")
        staged.replace(path)
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"{path} checksum differs")
    return ZipFile(path)


def elapsed_clock(row):
    hour, minute, sec, millis = map(int, row.split("_")[1].split("."))
    return ((hour * 60 + minute) * 60 + sec) * 1000 + millis


def responses(data):
    lines = data.decode("ascii").splitlines()
    origin = elapsed_clock(lines[0])
    event = np.array([[elapsed_clock(x) - origin for x in row.split(";")] for row in lines[1:]])
    onset = event[:, 0]
    rt = event[:, 1] - onset
    assert np.all(np.diff(onset) > 0) and np.all(rt > 0) and onset.min() > 0
    return onset, rt


def torch7(z, name):
    # The Torch7 reader uses numpy.fromfile for tensor storage.
    with z.open(name) as source, TemporaryFile() as stream:
        copyfileobj(source, stream)
        stream.seek(0)
        return torchfile.T7Reader(stream).read_obj()


@dataclass
class Session:
    person: int
    visit: int
    onset: np.ndarray
    raw: np.ndarray
    eyes: np.ndarray
    frames: np.ndarray
    use: np.ndarray


def read_original(z):
    root = z.namelist()[0]
    config = z.read(root + "datasets/eld2multid/dataset-build.lua").decode()
    subject_text = re.search(r"local all_subjects\s*=\s*\{([^}]+)\}", config)[1]
    people = list(map(int, re.findall(r"\d+", subject_text)))
    fold_text = config.split("local crossval_splits =")[1].split("print(")[0]
    validation = [list(map(int, re.findall(r"\d+", group))) for group in re.findall(r"\{([\s\d,]+)\}", fold_text)]
    assert len(people) == len(validation) == 29
    for person, holdout in zip(people, validation):
        assert len(set(holdout)) == 5 and person not in holdout and set(holdout) <= set(people)
    sessions = []
    traces = [n for n in z.namelist() if "/eld-seq/" in n and n.endswith(".t7")]
    released = set()
    for name in traces:
        person, visit = map(int, Path(name).stem.split("-"))
        released.add(person)
        if person not in people:
            continue
        onset, raw = responses(z.read(root + f"data/raw/rt/{person}-{visit}.txt"))
        eyes = torch7(z, name).astype(np.float32)
        assert eyes.shape == (18000, 2) and np.isfinite(eyes).all()
        frames = np.floor(onset.astype(np.float64) / 600000 * 18000).astype(int)
        use = np.flatnonzero(frames >= 1800)
        assert np.all(frames[use] <= len(eyes))
        sessions.append(Session(person, visit, onset, raw, eyes, frames, use))
    models = torch7(z, root + "models/eld2multid/eld2multid_0.35916242.net")
    assert len(models) == len(people)
    return people, validation, sorted(sessions, key=lambda s: (s.person, s.visit)), models, (len(released), len(traces))


def fold_means(people, validation, sessions):
    """The scalar training mean weights every 2-by-1800 input window equally."""
    totals = {p: 0.0 for p in people}
    weights = {p: 0 for p in people}
    for s in sessions:
        prefix = np.r_[0., np.cumsum(s.eyes.sum(axis=1, dtype=np.float64))]
        f = s.frames[s.use]
        totals[s.person] += np.sum(prefix[f] - prefix[f - 1800])
        weights[s.person] += f.size * 3600
    means = {}
    for test, val in zip(people, validation):
        train = [p for p in people if p != test and p not in val]
        means[test] = np.float32(sum(totals[p] for p in train) / sum(weights[p] for p in train))
    return means
