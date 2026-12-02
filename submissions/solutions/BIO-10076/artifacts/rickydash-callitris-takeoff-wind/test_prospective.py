"""Run prospective scorer on logical controls, including an exact 10% improvement."""
import csv
import json
import subprocess
import sys
from fractions import Fraction
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

directory = Path(__file__).resolve().parent
keys = ["location", "date", "height_m", "seed_id"]


def write(path, fields, table):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=keys+fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


with TemporaryDirectory() as temp:
    folder = Path(temp)
    p, q = folder/"registered.csv", folder/"observed.csv"
    roster, fixed, peers, threshold = [], [], [], []
    for place, day, h, i in product(range(4), ("2020-04-01","2020-04-04"), (1,2,3), range(5)):
        key = dict(zip(keys, (f"L{place}",day,h,i)))
        w = 3*(i+1)
        one, other = Fraction(w*h,3), Fraction((45-w)*h,12)
        roster.append({**key, "wind_ms":w})
        fixed.append({**key, "status":"observed", "landing_m":str(one)})
        peers.append({**key, "status":"observed", "landing_m":str(other)})
        # y=(10a+9b)/19 gives |a-y|/|b-y| = 9/10.
        threshold.append({**key, "status":"observed", "landing_m":str((10*one+9*other)/19)})
    def run(r, o, expected):
        write(p, ["wind_ms"], r)
        write(q, ["status","landing_m"], o)
        output = subprocess.check_output([sys.executable,str(directory/"prospective.py"),str(p),str(q)],text=True)
        result = json.loads(output)
        assert result["decision"] == expected, result
        return result
    assert run(roster, fixed,"supports")["relative_rmse_improvement"] == 1
    assert abs(run(roster,threshold,"supports")["relative_rmse_improvement"]-0.1) < 1e-12
    shifted = [{**r, "landing_m":str(Fraction(r["landing_m"])+1)} for r in peers]
    run(roster,shifted,"falsifies")
    run(roster,peers,"unresolved")
    run(roster,fixed[:-1],"unresolved")
    run(roster,[*fixed[:-1],{**fixed[-1],"status":"censored"}],"unresolved")
    run(roster[:-1],fixed[:-1],"unresolved")
    run(roster+[roster[0]],fixed,"unresolved")
    run(roster,fixed+[dict(fixed[-1], seed_id="unregistered")],"unresolved")
    run([{**roster[0],"wind_ms":"NaN"},*roster[1:]],fixed,"unresolved")
    # The perfect individual forecast also holds with unequal group sizes and dates.
    run([*roster,{**roster[0],"seed_id":"extra"}],[*fixed,{**fixed[0],"seed_id":"extra"}],"supports")
    third_r = [dict(r,date="2020-04-09") for r in roster if r["location"]=="L0" and r["date"]=="2020-04-01"]
    third_y = [dict(r,date="2020-04-09") for r in fixed if r["location"]=="L0" and r["date"]=="2020-04-01"]
    unbalanced = run([*roster,*third_r,dict(roster[0],seed_id="extra")],
                     [*fixed,*third_y,dict(fixed[0],seed_id="extra",landing_m="7")], "supports")
    # The sole 6 m error has weight 1/(4 locations × 3 dates × 3 heights × 6 seeds).
    assert abs(unbalanced["individual_rmse_m"]**2 - 1/6) < 1e-12
    print("Twelve prospective controls passed, including the exact 10% boundary and unequal sampling.")
