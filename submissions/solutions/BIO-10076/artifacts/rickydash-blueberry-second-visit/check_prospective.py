"""Exercise the new-field-trial scorer with synthetic rosters kept separate from the field result."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from prospective import CULTIVARS, IDENTITY, score


def write(path, header, rows):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def check(directory):
    roster_path, obs_path = directory/"roster.csv", directory/"observations.csv"
    roster, obs = [], []
    for cultivar in sorted(CULTIVARS):
        for farm in ("farm1","farm2"):
            for plant in range(12):
                for n in range(3):
                    for rep in (0,1):
                        key = [cultivar,farm,"block",str(plant),f"{n}-{rep}"]
                        roster.append(key+[n])
                        obs.append(key+[n,"H"*n,int(n==2 or (n==1 and rep==1))])
    rheader = IDENTITY+("assigned_visits",)
    oheader = IDENTITY+("observed_visits","visitor_sequence","fruit_set")
    write(roster_path,rheader,roster)
    write(obs_path,oheader,obs)
    result = score(roster_path,obs_path)
    assert result["status"]=="meets_prediction" and result["balanced_gain"]==3/16
    alternate = [r[:-1]+[0] if r[-3]==2 else r for r in obs]
    write(obs_path,oheader,alternate)
    result = score(roster_path,obs_path)
    assert result["status"]=="falsified" and result["balanced_gain"]==-5/16
    for incomplete in (obs[:-1], obs+[obs[0]], [obs[0][:-1]+[""]]+obs[1:],
                       [obs[0][:-3]+[1,"H",0]]+obs[1:]):
        write(obs_path,oheader,incomplete)
        assert score(roster_path,obs_path)["status"]=="inconclusive"
    for keep in (lambda r:r[1]=="farm1", lambda r:r[3]!="11", lambda r:r[4]!="2-1"):
        write(roster_path,rheader,[r for r in roster if keep(r)])
        write(obs_path,oheader,[r for r in obs if keep(r)])
        assert score(roster_path,obs_path)["status"]=="inconclusive"


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        check(Path(folder))
    print("Prospective scorer passed two complete and seven incomplete synthetic trials.")
