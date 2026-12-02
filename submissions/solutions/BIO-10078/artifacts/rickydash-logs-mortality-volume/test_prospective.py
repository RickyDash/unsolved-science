"""Controlled decision checks for the prospective field protocol."""
import copy
import math
from prospective import assess

def example(rate):
    roster, visits = [], []
    area=(4/1470)*100/65
    for i in range(4):
        for j in range(3):
            place={"stand":f"S{i}","plot":f"P{j}"}
            roster.append({**place,"area_ha":area,"start":2030,"end":2034,
                           "trees":[{"tag":str(k),"dbh_cm":25} for k in range(4)]})
            visits.append({**place,"year":2034,"trees":[{"tag":"0","fate":"dead","volume_m3":rate*4*area},
                          {"tag":"1","fate":"harvested"},{"tag":"2","fate":"alive"},{"tag":"3","fate":"alive"}]})
    return roster,visits

def check():
    linear, extra=.008*65,.004*(65-52.1)**2
    # In the interval between forecasts the exact 10% boundary solves 2*x - extra = .10*x.
    r,v=example(linear+extra/1.9)
    assert math.isclose(assess(r,v)["relative_gain"],.1,abs_tol=1e-12)
    assert assess(r,v)["decision"]=="supported"
    assert assess(*example(linear+extra))["decision"]=="supported"
    assert assess(*example(linear))["decision"]=="unresolved"
    assert assess(*example(0))["decision"]=="falsified"
    assert assess(r[:-1],v)["decision"]=="unresolved"
    assert assess(r[:-1],v[:-1])["decision"]=="unresolved"
    assert assess(r+ [r[0]],v)["decision"]=="unresolved"
    for typ in ("missing","unknown","duplicate","year","negative","harvested-volume","unregistered"):
        a=copy.deepcopy(v)
        if typ=="missing":a[0]["trees"].pop()
        if typ=="unknown":a[0]["trees"][1]["fate"]="unknown"
        if typ=="duplicate":a[0]["trees"][1]["tag"]="0"
        if typ=="year":a[0]["year"]=2036
        if typ=="negative":a[0]["trees"][0]["volume_m3"]=-1
        if typ=="harvested-volume":a[0]["trees"][1]["volume_m3"]=3
        if typ=="unregistered":a[0]["trees"][1]["tag"]="different tree"
        assert assess(r,a)["decision"]=="unresolved",typ
    # Duplicating a whole stand's set of plots under distinct plot IDs preserves its total weight.
    r,v=example(linear+extra)
    v[0]["trees"][0]["volume_m3"]=0
    wanted=assess(r,v)
    for i in range(3):
        r.append({**r[i],"plot":"added"+str(i)})
        v.append({**v[i],"plot":"added"+str(i)})
    assert math.isclose(assess(r,v)["full_mae"],wanted["full_mae"],abs_tol=1e-12)
    print("Prospective margin, weighting, controls and completeness checks passed.")

if __name__=="__main__":
    check()
