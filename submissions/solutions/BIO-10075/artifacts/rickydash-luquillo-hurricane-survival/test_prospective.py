import unittest
from prospective import evaluate, months_after
from datetime import date


def fixture():
    sites = []
    trees = []
    rows = []
    for site in ("north", "central", "south"):
        sites.append(
            {"site": site, "event": site + " event", "storm_date": "2024-02-29"}
        )
        for injury in ("Break", "Uprooting"):
            for n in range(30):
                tag = injury + str(n)
                trees.append(
                    {
                        "site": site,
                        "tag": tag,
                        "injury": injury,
                        "baseline_date": "2024-08-31",
                        "dbh_cm": 15,
                    }
                )
                rows.append(
                    {
                        "site": site,
                        "tag": tag,
                        "followup_date": "2029-08-31",
                        "status": "dead" if injury == "Uprooting" else "alive",
                    }
                )
    return {"sites": sites, "trees": trees}, rows


class FieldTrial(unittest.TestCase):
    def test_both_directions(self):
        registry, rows = fixture()
        self.assertEqual(evaluate(registry, rows)["status"], "meets_prediction")
        for row in rows:
            row["status"] = "alive"
        self.assertEqual(evaluate(registry, rows)["status"], "falsified")

    def test_missing_and_uncertain(self):
        registry, rows = fixture()
        self.assertEqual(evaluate(registry, rows[1:])["status"], "inconclusive")
        rows[0]["status"] = "unascertained"
        self.assertEqual(evaluate(registry, rows)["status"], "inconclusive")

    def test_coverage_and_dates(self):
        registry, rows = fixture()
        self.assertEqual(months_after(date(2024, 8, 31), 57), date(2029, 5, 31))
        rows[0]["followup_date"] = "2029-05-30"
        self.assertEqual(evaluate(registry, rows)["status"], "inconclusive")
        registry["trees"].pop(0)
        self.assertEqual(evaluate(registry, rows[1:])["status"], "inconclusive")

    def test_one_event_per_site_and_unique_tags(self):
        registry, rows = fixture()
        with self.assertRaises(ValueError):
            evaluate(registry, rows + rows[:1])
        registry["sites"][0]["event"] = registry["sites"][1]["event"]
        with self.assertRaises(ValueError):
            evaluate(registry, rows)

    def test_equal_event_and_injury_weighting(self):
        registry, rows = fixture()
        for row in rows:
            if row["site"] == "central":
                row["status"] = "alive"
        base = evaluate(registry, rows)
        for t, r in zip(list(registry["trees"]), list(rows)):
            if t["site"] == "central" and t["injury"] == "Break":
                registry["trees"].append({**t, "tag": t["tag"] + "b"})
                rows.append({**r, "tag": r["tag"] + "b"})
        self.assertEqual(
            evaluate(registry, rows)["balanced_gain"], base["balanced_gain"]
        )


if __name__ == "__main__":
    unittest.main()
