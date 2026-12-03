"""Synthetic clustered, dispersed and incomplete cases exercise the independent new-trial scorer."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from prospective import KEY, HABITATS, score


def write(path,header,rows):
    with path.open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def run(folder):
    rpath,opath=folder/"roster.csv",folder/"assessments.csv"
    roster,clustered,dispersed=[],[],[]
    for woodland in ("w1","w2","w3"):
        for habitat in sorted(HABITATS):
            for place in range(10):
                for seed in range(9):
                    key=(woodland,habitat,f"s{place}",str(seed))
                    roster.append((*key,f"mother{(place+seed)%10}"))
                    clustered.append((*key,1,int(place==0)))
                    dispersed.append((*key,1,int(seed==0)))
    rheader=KEY+("mother",)
    oheader=KEY+("emerged","alive_october")
    write(rpath,rheader,roster)
    write(opath,oheader,clustered)
    result=score(rpath,opath)
    assert result["status"]=="meets_prediction" and result["woodlands"]["w1"]["occupied"]==3
    write(opath,oheader,dispersed)
    assert score(rpath,opath)["status"]=="falsified"
    partial=[r for r in clustered if r[2] not in {"s8","s9"}]
    write(opath,oheader,partial)
    assert score(rpath,opath)["woodlands"]["w3"]["complete"]==24
    for records in ([r for r in partial if r[2]!="s7"],clustered+[clustered[0]],clustered+[("extra","tree","s","q",1,0)],
                    [clustered[0][:-2]+(0,1)]+clustered[1:],[r[:-1]+(0,) for r in clustered]):
        write(opath,oheader,records)
        assert score(rpath,opath)["status"]=="inconclusive"
    for records in ([r for r in roster if r[0]!="w3"],[r for r in roster if r[2]!="s9"],
                    [r[:-1]+("mother1",) for r in roster],roster[1:]):
        ids={r[:4] for r in records}
        write(rpath,rheader,records)
        write(opath,oheader,[r for r in clustered if r[:4] in ids])
        assert score(rpath,opath)["status"]=="inconclusive"


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        run(Path(folder))
    print("Synthetic field scorer passed three assessable and nine inconclusive cases.")
