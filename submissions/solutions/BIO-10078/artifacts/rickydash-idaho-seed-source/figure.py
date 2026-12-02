"""Display the original measured distances and occupancy at each of the six springs."""
import argparse
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--table",type=Path,default=Path("results/belts.csv"))
    p.add_argument("--out",type=Path,default=Path("idaho-belts.png"))
    args=p.parse_args()
    with args.table.open() as f:
        rows=[r for r in csv.DictReader(f) if r["primary"]=="True" and r["distance_m"]]
    sites=sorted({(r["fire_year"],r["spring"]) for r in rows},key=lambda p:(p[0],p[1]))
    fig,ax=plt.subplots(figsize=(8.1,4),layout="constrained")
    occupied,empty="#205d53","#aa412d"
    for i,(yr,spring) in enumerate(sites):
        sub=[r for r in rows if r["spring"]==spring]
        ds=sorted(float(r["distance_m"]) for r in sub)
        ax.plot([ds[0],ds[-1]],[i,i],color="#d2dad4",zorder=1,linewidth=1)
        for r in sub:
            alive=int(r["stems"])>0
            ax.scatter(float(r["distance_m"]),i,s=68,marker="o" if alive else "s",
                       facecolor=occupied if alive else "white",edgecolor=occupied if alive else empty,
                       linewidth=1.6,zorder=3)
    ax.axvline(95,ls="--",lw=1.25,color="#594a40",zorder=0)
    ax.text(99,len(sites)-.24,"95 m cutoff",fontsize=10,va="center",color="#594a40")
    ax.set_xlim(0,405)
    ax.set_ylim(-.6,len(sites)-.03)
    ax.set_yticks(range(len(sites)),[f"{s} ({y})" for y,s in sites])
    ax.set_xticks([0,50,100,150,200,250,300,350,400])
    ax.set_xlabel("Mean distance to the ten nearest surviving seed trees (m)")
    ax.set_title("Conifers on 14 survey belts at six Idaho springs",loc="left",fontsize=14,fontweight="semibold")
    for spine in ["top","right","left"]:
        ax.spines[spine].set_visible(False)
    ax.tick_params(axis="y",length=0,pad=8)
    ax.grid(axis="x",color="#e5e8e4",lw=.7,zorder=0)
    handles=[Line2D([],[],linestyle="none",marker="o",markerfacecolor=occupied,markeredgecolor=occupied,
                    markersize=7,label="Conifers present"),
             Line2D([],[],linestyle="none",marker="s",markerfacecolor="white",markeredgecolor=empty,
                    markersize=7,label="No conifers recorded")]
    fig.legend(handles=handles,loc="outside lower center",ncol=2,frameon=False)
    fig.savefig(args.out,dpi=160,facecolor="white")
    plt.close(fig)

if __name__=="__main__":
    main()
