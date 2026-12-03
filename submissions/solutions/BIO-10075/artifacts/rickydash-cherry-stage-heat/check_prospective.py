"""Synthetic boundary, enrollment and weighting checks for the prospective scorer."""
from math import isclose
from prospective import score


def fixtures(gains=(2, 2, 2, 2), years=(2027, 2028)):
    r, o, w = [], [], []
    for i, gain in enumerate(gains):
        garden = f"Garden {i}"
        for yr in years:
            for d in range(6, 19):
                w.append(dict(garden=garden, date=f"{yr}-03-{d:02}", tmin_c="6.2", tmax_c="10.2"))
            for t in range(10):
                row = dict(garden=garden, year=str(yr), tree=f"Tree {t}")
                r.append(row)
                # Daily thermal gain is exactly 5.4. The forecast crosses after two whole days.
                if gain >= 0:
                    first, seventy = 10, 10+gain
                else:
                    first, seventy = 10+gain, 10
                o.append(dict(row, first_puffy=f"{yr}-03-{first:02}", puffy70=f"{yr}-03-{seventy:02}",
                              peak70=f"{yr}-03-12"))
    return r, o, w


def check():
    count = 0
    def expect(inputs, status, **expected):
        nonlocal count
        result = score(*inputs)
        assert result["status"] == status and all(result[k] == v for k,v in expected.items()), result
        count += 1

    r,o,w = fixtures()
    expect((r,o,w), "supported", mean_gain_days=2, tree_seasons=80, garden_seasons=8)
    expect(fixtures((2,2,2,-2)), "supported", positive_gardens=3, mean_gain_days=1)
    expect(fixtures((1,1,1,0)), "falsified", positive_gardens=3, mean_gain_days=.75)
    expect(fixtures((2,2,0,0)), "falsified", mean_gain_days=1, positive_gardens=2)
    expect(fixtures((0,0,0,0)), "falsified", mean_gain_days=0)
    expect(fixtures((2,2,2)), "inconclusive")
    expect(fixtures(years=(2027,)), "inconclusive")
    expect((r[:-1],o[:-1],w), "inconclusive")
    expect((r, o[1:], w), "inconclusive")
    expect((r+[r[0]],o,w), "inconclusive")
    expect((r,o+[o[0]],w), "inconclusive")
    expect((r[1:],o,w), "inconclusive")
    expect((r,[dict(o[0], tree="unenrolled")]+o[1:],w), "inconclusive")
    expect((r,[dict(o[0], puffy70="2027-03-08")]+o[1:],w), "inconclusive")
    expect((r,[dict(o[0], peak70="")]+o[1:],w), "inconclusive")
    expect((r,o,[x for x in w if x["date"] != "2027-03-11"]), "inconclusive")
    expect((r,o,[dict(w[0],tmin_c="nan")]+w[1:]), "inconclusive")
    expect((r,o,[dict(w[0],tmax_c="1.0")]+w[1:]), "inconclusive")
    expect((r,o,w+[w[0]]), "inconclusive")
    # One extra year in one garden, and more trees in that year, must not dominate the estimate.
    extra_r,extra_o,extra_w = fixtures((-2,),years=(2029,))
    extended_r = extra_r + [dict(row,tree=row["tree"]+" extra") for row in extra_r]
    extended_o = extra_o + [dict(row,tree=row["tree"]+" extra") for row in extra_o]
    combined = score(r+extended_r, o+extended_o, w+extra_w)
    assert combined["status"] == "supported" and isclose(combined["mean_gain_days"],5/3)
    count += 1
    return count


if __name__ == "__main__":
    print(f"{check()} synthetic prospective checks passed")
