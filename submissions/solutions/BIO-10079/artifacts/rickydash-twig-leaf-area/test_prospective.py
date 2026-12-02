"""Exercise complete, falsifying and incomplete field registers with analytical toy data."""
import csv
import tempfile
import unittest
from itertools import product
from pathlib import Path

from prospective import AREAS, IDS, assess


def save(path, names, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=names, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


class FieldProtocol(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        self.reg = folder / "register.csv"
        self.obs = folder / "observations.csv"
        self.rows = []
        for site, taxon, plant, twig in product(range(4), range(10), range(3), range(3)):
            area = 2.0 ** (taxon / 2)
            self.rows.append(dict(site=site, taxon=f"T {taxon}", plant=plant, twig=twig,
                                  twig_mm2=area, leaf_mm2=10 * area ** 0.939))
        save(self.reg, IDS, self.rows)

    def evaluate(self, rows):
        save(self.obs, IDS + AREAS, rows)
        return assess(self.reg, self.obs)

    def test_correct_slope(self):
        out = self.evaluate(self.rows)
        self.assertEqual(out["status"], "meets_prediction")
        self.assertAlmostEqual(out["summary"]["fig_relative_gain"], 1)

    def test_reversed_slope(self):
        out = self.evaluate([dict(r, leaf_mm2=1 / r["leaf_mm2"]) for r in self.rows])
        self.assertEqual(out["status"], "falsified")

    def test_missing_duplicate_zero_or_invalid(self):
        cases = [self.rows[:-1], self.rows + self.rows[:1],
                 [dict(r, leaf_mm2=1) for r in self.rows],
                 [dict(self.rows[0], twig_mm2="nan")] + self.rows[1:]]
        for rows in cases:
            with self.subTest(length=len(rows)):
                self.assertEqual(self.evaluate(rows)["status"], "inconclusive")

    def test_inadequate_sites(self):
        rows = [r for r in self.rows if r["site"] != 3]
        save(self.reg, IDS, rows)
        self.assertEqual(self.evaluate(rows)["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
