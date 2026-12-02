"""Display measured October cover changes at each qualifying water rise."""
import argparse
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def plot(source, destination):
    with source.open(newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["exposure"]=="rise"]
    groups = {}
    for r in rows:
        groups.setdefault(int(r["year"]), []).append(r)
    fig, axes = plt.subplots(1,len(groups),figsize=(9.1,4.4),sharey=True,layout="constrained")
    colors=("#075c58","#a24625")
    for ax,(year,items) in zip(axes,sorted(groups.items())):
        for i,r in enumerate(items):
            vals=[float(r["change_pp"]),float(r["later_change_pp"])]
            ax.plot([i,i],vals,color="#adb9bd",lw=1,zorder=1)
            for y,marker,c in zip(vals,["o","^"],colors):
                ax.scatter(i,y,s=39,marker=marker,color=c,edgecolor="white",linewidth=.4,zorder=3)
        ax.axhline(0,color="#6d7477",lw=.8)
        ax.axhline(10,color="#75551a",lw=1.1,ls="--")
        ax.set_title(str(year),fontweight="bold")
        ax.set_xticks(range(len(items)),[r["plot"] for r in items])
        ax.set_xlim(-.6,len(items)-.4)
        ax.spines[["top","right"]].set_visible(False)
        ax.tick_params(axis="both",length=3)
    axes[0].set_ylabel("Change from preceding October\n(percentage points)")
    fig.supxlabel("SPRUCE enclosure",fontsize=10)
    axes[0].set_ylim(-28,23)
    controls=[Line2D([],[],color=colors[0],ls="",marker="o",label="First autumn"),
              Line2D([],[],color=colors[1],ls="",marker="^",label="Following autumn"),
              Line2D([],[],color="#75551a",ls="--",label="10-point gain")]
    fig.legend(handles=controls,loc="outside upper center",ncol=3,frameon=False)
    fig.savefig(destination,dpi=160)
    plt.close(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episodes",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    plot(args.episodes,args.out)
