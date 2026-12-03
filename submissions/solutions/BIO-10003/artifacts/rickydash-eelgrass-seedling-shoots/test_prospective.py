"""Synthetic checks for the separate registered eelgrass trial."""

import unittest
from prospective import score


def fixture():
    areas,plants,searches,outcomes=[],[],[],[]
    for i in range(6):
        site=str(i)
        for area in ("north","south"):
            areas.append(dict(site=site,area=area,baseline_date="2028-05-10"))
            searches.append(dict(site=site,area=area,survey_date="2028-07-10",coverage="complete"))
        for group,shoots in (("multi",3),("single",1)):
            for j in range(10):
                tag=group+str(j)
                plants.append(dict(site=site,area=("north","south")[j%2],tag=tag,shoots=str(shoots)))
                outcome="redetected" if group=="multi" and j==0 else "not_redetected"
                outcomes.append(dict(site=site,tag=tag,status=outcome))
    return areas,plants,searches,outcomes


class Trial(unittest.TestCase):
    def test_threshold(self):
        r=score(*fixture())
        self.assertEqual((r["outcome"],r["equal_site_difference_pp"],r["registered_plants"]),("met",10,120))

    def test_equal_site_weights(self):
        a,p,s,o=fixture()
        for j in range(10):
            p.append(dict(site="0",area="north",tag=f"extra{j}",shoots="2"))
            o.append(dict(site="0",tag=f"extra{j}",status="not_redetected"))
        r=score(a,p,s,o)
        self.assertEqual(r["outcome"],"falsified")
        self.assertAlmostEqual(r["equal_site_difference_pp"],(5+10*5)/6)

    def test_completed_search_with_no_plant(self):
        a,p,s,o=fixture()
        for row in o:row["status"]="not_redetected"
        r=score(a,p,s,o)
        self.assertEqual((r["outcome"],r["equal_site_difference_pp"]),("falsified",0))

    def test_bad_registration(self):
        a,p,s,o=fixture()
        for areas,plants in ((a[:-2],p),(a+[a[0]],p),(a,p[:-1]),(a,p+[p[0]]),
                             (a,p[:-1]+[dict(p[-1],shoots="0")])):
            self.assertEqual(score(areas,plants,s,o)["outcome"],"inconclusive")

    def test_missing_search_or_status(self):
        a,p,s,o=fixture()
        for searches,outcomes in ((s[:-1],o),(s[:-1]+[dict(s[-1],coverage="partial")],o),
                                  (s[:-1]+[dict(s[-1],survey_date="2028-08-02")],o),
                                  (s,o[:-1]),(s,o+[o[0]]),(s,o[:-1]+[dict(o[-1],status="unknown")])):
            self.assertEqual(score(a,p,searches,outcomes)["outcome"],"inconclusive")


if __name__=="__main__":
    unittest.main()
