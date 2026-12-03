"""Synthetic prospective scorer tests. No archived field data enter these test cases."""

import unittest
from prospective import score


def fixture():
    plots, baseline, followup = [], [], []
    for j in range(12):
        for arm in ("harrow","plough"):
            site, meadow = str(j), arm+"field"
            plots.append(dict(site=site,arm=arm,meadow=meadow,plot_a="west",plot_b="east",treatment_date="2027-06-20"))
            for i in range(20 if arm=="harrow" else 10):
                taxon=f"taxon{i}"
                origin="east" if i%2==0 else "west"
                baseline.append(dict(site=site,meadow=meadow,taxon=taxon,origin=origin,baseline_date="2026-06-02"))
                for plot in ("west","east"):
                    # One origin-only record among 20 makes exactly the registered five-point margin.
                    present=arm=="harrow" and i==0 and plot==origin
                    followup.append(dict(site=site,meadow=meadow,taxon=taxon,plot=plot,
                                        survey_date="2031-06-02",status="present" if present else "absent"))
    return plots, baseline, followup


class Trial(unittest.TestCase):
    def test_exact_boundary_and_unequal_denominators(self):
        r=score(*fixture())
        self.assertEqual((r["outcome"],r["sites"],r["equal_site_difference_pp"]),("met",12,5))

    def test_different_location_and_both(self):
        p,b,f=fixture()
        for row in f:
            if row["meadow"]=="harrowfield" and row["taxon"]=="taxon0":
                row["status"]="present" if row["plot"]=="west" else "absent"
        self.assertEqual(score(p,b,f)["equal_site_difference_pp"],-5)
        for row in f: row["status"]="present"
        r=score(p,b,f)
        self.assertEqual((r["outcome"],r["equal_site_difference_pp"]),("falsified",0))

    def test_site_weighting(self):
        p,b,f=fixture()
        # Keep only one eligible harrow taxon at the first site. Every site still has equal weight.
        b=[x for x in b if not (x["site"]=="0" and x["meadow"]=="harrowfield" and x["taxon"]!="taxon0")]
        f=[x for x in f if not (x["site"]=="0" and x["meadow"]=="harrowfield" and x["taxon"]!="taxon0")]
        self.assertAlmostEqual(score(p,b,f)["equal_site_difference_pp"],(100+11*5)/12)

    def test_incomplete_registration(self):
        p,b,f=fixture()
        for badp in (p[:-1],p+[p[0]],p[:-1]+[dict(p[-1],plot_a="east")]):
            self.assertEqual(score(badp,b,f)["outcome"],"inconclusive")
        for badb in (b+[b[0]],b[:-1]+[dict(b[-1],origin="elsewhere")],
                     [x for x in b if (x["site"],x["meadow"])!=("0","harrowfield")]):
            self.assertEqual(score(p,badb,f)["outcome"],"inconclusive")

    def test_unresolved_terminal_census(self):
        p,b,f=fixture()
        for bad in (f[:-1],f+[f[0]],f[:-1]+[dict(f[-1],status="unresolved")],
                    f[:-1]+[dict(f[-1],survey_date="2030-06-02")],
                    f[:-1]+[dict(f[-1],plot="new")],f[:-1]+[dict(f[-1],taxon="new")]):
            self.assertEqual(score(p,b,bad)["outcome"],"inconclusive")


if __name__ == "__main__":
    unittest.main()
