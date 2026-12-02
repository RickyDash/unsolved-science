"""Plot paired sensor measurements and annual medians at the 75% camera date."""
import argparse
import csv
from pathlib import Path
from statistics import median
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table",type=Path,default=Path("results/sensor_year.csv"))
    parser.add_argument("--out",type=Path,default=Path("canopy-light.png"))
    args=parser.parse_args()
    with args.table.open() as csvfile:
        rows=[r for r in csv.DictReader(csvfile) if r["scenario"]=="primary" and r["status"]=="eligible"]
    sites=sorted({r["plot"] for r in rows})
    years=sorted({int(r["year"]) for r in rows})
    offsets={s:(i-(len(sites)-1)/2)*.065 for i,s in enumerate(sites)}
    plt.rcParams.update({"font.size":11,"axes.spines.top":False,"axes.spines.right":False})
    fig,(left,right)=plt.subplots(1,2,figsize=(10.7,4.4),layout="constrained")
    for ax,col,scale,title,unit in (
        (left,"remaining",100,"Seasonal light decline still to come","Remaining decline (%)"),
        (right,"lag_days",1,"Time to near-summer shade","Days after the camera threshold"),
    ):
        for yr in years:
            part=[(r["plot"],float(r[col])*scale) for r in rows if r[col] and int(r["year"])==yr]
            ax.scatter([yr+offsets[s] for s,_ in part],[v for _,v in part],marker="o",s=30,
                       color="#317f79",alpha=.76,linewidth=0,clip_on=False,zorder=3)
            ax.scatter(yr,median(v for _,v in part),marker="_",s=235,color="#17282a",linewidth=2.4,zorder=4)
        ax.set_xticks(years,years,rotation=38,ha="right")
        ax.set_xlim(2014.5,2023.5)
        ax.set_title(title,loc="left",fontweight="semibold",pad=10,fontsize=13)
        ax.set_xlabel("Spring")
        ax.set_ylabel(unit)
        ax.grid(axis="y",color="#dbe1dd",linewidth=.7,zorder=0)
    left.axhline(10,color="#9e4a29",linestyle="--",linewidth=1.3,zorder=2)
    left.set_ylim(0,58)
    right.set_ylim(0,21)
    right.set_yticks([0,5,10,15,20])
    marks=[Line2D([0],[0],marker="o",linestyle="none",color="#317f79",label="Understory sensor",markersize=6),
           Line2D([0],[0],marker="_",linestyle="none",color="#17282a",label="Annual median",markersize=14,markeredgewidth=2),
           Line2D([0],[0],linestyle="--",color="#9e4a29",label="10% tolerance")]
    fig.legend(handles=marks,loc="outside lower center",ncol=3,frameon=False)
    fig.savefig(args.out,dpi=155,facecolor="white")
    plt.close(fig)


if __name__=="__main__":
    main()
