"""Apply the prespecified COPS clinical and diary inclusion rules."""

import csv
from dataclasses import dataclass
import math
from pathlib import Path

from fetch import catalog


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True, order=True)
class Hour:
    day: int
    end: int
    visit: str
    state: int
    tremor: int
    left: str
    right: str

    @property
    def key(self):
        return self.day * 24 + self.end


def eligible_hours(rows):
    hours = []
    awake = {
        "Severe Akinesia": -3,
        "Discomforting Akinesia": -2,
        "Slight Akinesia": -1,
        "Good Kinesia": 0,
        "Slight Dyskinesia": 1,
        "Discomforting Dyskinesia": 2,
        "Severe Dyskinesia": 3,
    }
    for row in rows:
        state = awake.get(row["Kinesia"])
        if state is not None and number(row["KinesiaScore"]) != state:
            raise ValueError("Awake kinetic label and released score disagree")
        tremor = number(row["TremorScore"])
        visit = row["Visit"].lower()
        names = [row["WearableData" + side + "ZIP"] for side in ("Left", "Right")]
        if (
            row["WearableDataAvailability"] != "Wearable Worn"
            or state is None
            or tremor not in (0, 1, 2)
            or visit not in ("inpatient", "outpatient", "mixed")
            or not all(n.lower().endswith(".zip") and n == Path(n).name for n in names)
        ):
            continue
        day = int(row["Day"].split()[0])
        end = int(row["Time"].split()[0])
        hours.append(Hour(day, end, visit, int(state), int(tremor), *names))
    if len({h.key for h in hours}) != len(hours):
        raise ValueError("Duplicate diary hour")
    return sorted(hours)


def clinical(directory, state):
    matches = list(directory.glob("*_UPDRS_" + state + ".csv"))
    if not matches:
        return None
    if len(matches) != 1:
        raise ValueError("Multiple examinations for the same source state")
    rows = table(matches[0])
    if len(rows) != 1:
        raise ValueError("Expected one clinical examination row")
    r = rows[0]
    left = number(r["Item3c_TremorAtRestLeftArm"])
    right = number(r["Item3b_TremorAtRestRightArm"])
    if left not in range(5) or right not in range(5):
        return None
    return {
        "left": int(left),
        "right": int(right),
        "days": number(r["DaysSinceExamination"]),
        "med": number(r["MedicationState"]),
        "dbs": number(r["DBSState"]),
    }


def selection(cache):
    subjects = {}
    for record in catalog():
        person = Path(record["archive"]).stem
        directory = cache / person
        off, on = (clinical(directory, state) for state in ("OFF", "ON"))
        entry = {"off": off, "on": on, "primary": [], "pair": None}
        subjects[person] = entry
        if not off or off["left"] == off["right"]:
            continue
        files = list(directory.glob("*_symptomdiary.csv"))
        if len(files) != 1:
            raise ValueError(f"Expected one diary for {person}")
        hours = eligible_hours(table(files[0]))
        positive = [hour for hour in hours if hour.tremor > 0]
        if not positive:
            continue
        indices = sorted({0, (len(positive) - 1) // 2, len(positive) - 1})
        entry["primary"] = [positive[i] for i in indices]
        entry["center"] = positive[(len(positive) - 1) // 2]
        negative = [hour for hour in hours if hour.tremor == 0]
        matched = [
            (yes, no)
            for yes in positive
            for no in negative
            if (yes.end, yes.visit, yes.state) == (no.end, no.visit, no.state)
        ]
        if matched:
            entry["pair"] = min(
                matched, key=lambda p: (abs(p[0].day - p[1].day), min(p[0].key, p[1].key), p[0].key)
            )
    return subjects


def selected_hours(entry):
    return sorted(set(entry["primary"]).union(entry["pair"] or ()))
