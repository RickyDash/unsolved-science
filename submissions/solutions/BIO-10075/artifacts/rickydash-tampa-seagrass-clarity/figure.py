"""Show complete-revisit contrasts separately from worst-case missing-outcome bounds."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot(modern, earlier, path):
    fig,ax=plt.subplots(figsize=(7.7,3.7),layout="constrained")
    labels,at=[],[]
    for height,name,source in ((3.4,"2016–2025",modern),(1.3,"2001–2014",earlier)):
        r=json.loads(source.read_text())["primary"]
        value=r["equal_transect_contrast_pp"]
        lo,hi=r["missing_outcome_bounds"]["bounds_pp"]
        ax.scatter(value,height,s=45,color="#156058",zorder=3)
        ax.annotate(f"{value:+.1f}",(value,height),xytext=(0,7),textcoords="offset points",ha="center",fontsize=9)
        y=height-0.85
        ax.plot([lo,hi],[y,y],color="#855936",lw=3,solid_capstyle="butt")
        ax.vlines([lo,hi],y-0.09,y+0.09,color="#855936",lw=1.5)
        for v in (lo,hi):
            ax.annotate(f"{v:+.1f}",(v,y),xytext=(0,6),textcoords="offset points",ha="center",fontsize=9)
        at.extend((height,y))
        labels.extend((f"{name} complete ({r['informative_transects']} transects)",
                       f"Missing outcomes allowed ({r['missing_outcome_bounds']['transects']})"))
    ax.axvline(0,color="#596363",lw=1)
    ax.axhline(1.95,color="#d9dfdd",lw=0.8)
    ax.set_yticks(at,labels)
    ax.set_ylim(-0.05,4.05)
    ax.set_xlim(-105,47)
    ax.set_xticks([-100,-75,-50,-25,0,25])
    ax.grid(axis="x",lw=0.6,color="#e1e6e3")
    ax.set_axisbelow(True)
    ax.set_xlabel("Outer minus landward loss, failed minus attained years\n(percentage points)",labelpad=7)
    ax.set_title("Seagrass loss at paired Tampa Bay survey marks",loc="left",weight="bold",fontsize=12,pad=7)
    ax.spines[["top","right","left"]].set_visible(False)
    ax.spines["bottom"].set_color("#aab3ae")
    ax.tick_params(axis="y",length=0,pad=7,labelsize=9)
    fig.savefig(path,dpi=160,facecolor="white",metadata={"Software":"Matplotlib"})
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modern",type=Path,default=Path("results/scores.json"))
    p.add_argument("--earlier",type=Path,default=Path("results-earlier/scores.json"))
    p.add_argument("--out",type=Path,default=Path("paired-loss.png"))
    o=p.parse_args()
    plot(o.modern,o.earlier,o.out)
