"""Small known-answer checks for the independent future field prediction."""

import unittest

from prospective import score


def trial(curve):
    registration, harvest = [], []
    for site in "ABCD":
        for year in (2030, 2031):
            for i, z in enumerate([-0.12, 0, 0.15, 0.3, 0.55, 0.78, 0.99]):
                for unit in range(3):
                    row = dict(
                        estuary=site, level=str(i), year=year, unit=f"{i}-{unit}"
                    )
                    registration.append(
                        dict(**row, z_m_msl=z, mhw_m_msl=0.55, mmmhw_m_msl=0.95)
                    )
                    upper = {"monthly": 1.05, "mean": 0.55}[curve]
                    m = 100 * max(0, 1 - ((2 * z + 0.1 - upper) / (upper + 0.1)) ** 2)
                    harvest.append(
                        dict(
                            **row, dry_mass_g=m, area_m2=1, harvest_date=f"{year}-08-15"
                        )
                    )
    return registration, harvest


class ProspectiveChecks(unittest.TestCase):
    def test_expected_advantage(self):
        self.assertEqual(score(*trial("monthly"))["outcome"], "supported")

    def test_competing_curve(self):
        register, harvest = trial("mean")
        for row in harvest:
            if row["year"] == 2031:
                row["dry_mass_g"] += 5
        self.assertEqual(score(register, harvest)["outcome"], "falsified")

    def test_incomplete_and_duplicate(self):
        register, harvest = trial("monthly")
        for a, b in [
            (register, harvest[1:]),
            (register, harvest + harvest[:1]),
            (register + [register[0]], harvest),
            (register[1:], harvest[1:]),
        ]:
            self.assertEqual(score(a, b)["outcome"], "inconclusive")

    def test_null_reference(self):
        register, harvest = trial("monthly")
        for r in harvest:
            r["dry_mass_g"] = 0
        self.assertEqual(score(register, harvest)["outcome"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
