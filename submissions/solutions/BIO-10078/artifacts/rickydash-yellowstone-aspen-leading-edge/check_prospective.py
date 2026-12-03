"""Synthetic complete, threshold and inconclusive cases for the future trial only."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from prospective import score

R=("landscape","stand","pair","baseline_year","belt_n","belt_max_cm","stand_top_n","stand_top_max_cm")
O=("landscape","stand","year","complete","belt_n","belt_max_cm")


def write(path,columns,rows):
    with path.open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)


def check(folder):
    roster,obs=[],[]
    for site in range(4):
        for pair in range(10):
            for signal in range(2):
                key=(str(site),f"p{pair}-{signal}")
                roster.append((*key,str(pair),2027,1,120,5,240 if signal else 180))
                if pair==0 and signal==1:
                    obs.append((*key,2032,1,1,201))
                else:
                    obs.append((*key,2032,1,0,""))
    rp,op=folder/"roster.csv",folder/"obs.csv"
    write(rp,R,roster)
    write(op,O,obs)
    res=score(rp,op)
    assert res["status"]=="meets_prediction" and res["equal_landscape_rd_pp"]==10
    all_empty=[(*x[:4],0,"") for x in obs]
    write(op,O,all_empty)
    res=score(rp,op)
    assert res["status"]=="falsified" and res["equal_landscape_rd_pp"]==0
    for bad in (obs[:-1],obs+[obs[0]],[(*obs[0][:2],2031,*obs[0][3:])]+obs[1:],
                [(*obs[0][:3],0,*obs[0][4:])]+obs[1:],[(*obs[0][:4],1,601)]+obs[1:]):
        write(op,O,bad)
        assert score(rp,op)["status"]=="inconclusive"
    for bad in ([r for r in roster if r[0]!="3"],[r for r in roster if r[2]!="9"],
                [(*roster[0][:5],70,*roster[0][6:])]+roster[1:],
                [(*roster[0][:-1],240)]+roster[1:],roster+[roster[0]]):
        keys={x[:2] for x in bad}
        write(rp,R,bad)
        write(op,O,[x for x in obs if x[:2] in keys])
        assert score(rp,op)["status"]=="inconclusive"


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        check(Path(folder))
    print("Future scorer passed the exact threshold, a falsification and ten incomplete or invalid trials.")
