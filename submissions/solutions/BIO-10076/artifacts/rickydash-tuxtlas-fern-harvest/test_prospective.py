"""Synthetic scoring checks for the prospective trial. These fixtures are not field results."""

from datetime import date, timedelta
from itertools import product
import unittest

from prospective import SPECIES, TREATMENTS, score


def fixture(spread="coincident"):
    register, census = [], []
    start = date(2027, 6, 16)
    for site, size in (("one", 8), ("two", 10)):
        for b, treatment, s, seed in product(range(size), TREATMENTS, SPECIES, range(10)):
            tag = f"{b}-{treatment[0]}-{treatment[1]}-{s[0]}-{seed}"
            empty = b < size // 2
            if spread == "opposed" and s == SPECIES[1]:
                empty = not empty
            status = "checked_empty" if empty or seed else "recovered"
            register.append(dict(site=site, parent=str(b), subplot="a", species=s, tag=tag,
                                 aboveground=treatment[0], belowground=treatment[1], sown_date=start.isoformat()))
            census.append(dict(site=site, tag=tag, survey_date=(start+timedelta(days=712)).isoformat(),
                               status=status))
    return register, census


class FieldScorer(unittest.TestCase):
    def test_equal_site_weights(self):
        register, census = fixture()
        result = score(register, census)
        self.assertEqual(result["outcome"], "met")
        self.assertEqual(result["registered_seeds"], 1440)
        self.assertAlmostEqual(result["equal_site_excess_pp"], (200/7 + 250/9) / 2)

    def test_opposed_empty_lots(self):
        register, census = fixture("opposed")
        result = score(register, census)
        self.assertEqual(result["outcome"], "falsified")
        self.assertAlmostEqual(result["equal_site_excess_pp"], -(200/7 + 250/9)/2)

    def test_zeros(self):
        register, census = fixture()
        for row in census:
            row["status"] = "checked_empty"
        result = score(register, census)
        self.assertEqual((result["outcome"], result["equal_site_excess_pp"]), ("falsified",0))

    def test_missing_duplicate_or_unknown_census(self):
        register, census = fixture()
        for wrong in (census[:-1], census+[census[-1]],
                      census[:-1]+[dict(census[-1], status="unknown")],
                      census[:-1]+[dict(census[-1], survey_date="2035-01-01")],
                      census[:-1]+[dict(census[-1], tag="unregistered")]):
            self.assertEqual(score(register, wrong)["outcome"], "inconclusive")

    def test_incomplete_registration(self):
        register, census = fixture()
        for wrong in (register[:-1], register+[register[-1]],
                      [r for r in register if r["site"] == "two"],
                      [r for r in register if (r["site"], r["parent"]) != ("one","0")],
                      register[:-1]+[dict(register[-1], subplot="b")]):
            self.assertEqual(score(wrong, census)["outcome"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
