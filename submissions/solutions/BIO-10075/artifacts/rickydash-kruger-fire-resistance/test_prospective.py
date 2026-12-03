"""Exercise scorer rules with constructed records that carry no field evidence."""
import json
from pathlib import Path
import unittest

from prospective import evaluate


class FieldScorerTest(unittest.TestCase):
    def setUp(self):
        self.par = json.loads((Path(__file__).parent / "results/scores.json").read_text())["future_coefficients"]
        self.events, self.roster, self.outcomes = [], [], []
        for reserve in ("A", "B", "C"):
            self.events.append(dict(reserve=reserve, fire="F", fire_date="2030-09-30",
                                    late_start="2030-09-01", late_end="2030-10-31"))
            for n in range(40):
                h = (0.55, 1.9, 2.1, 2.54)[n % 4]
                k = dict(reserve=reserve, fire="F", tag=str(n))
                self.roster.append(dict(**k, height_date="2030-09-15", height_m=str(h)))
                self.outcomes.append(dict(**k, visit="2031-03-30", following_growing_season="yes",
                                          exposed="yes", stem_status="persisted" if h >= 1.9 else "topkilled",
                                          basal_regrowth="no"))

    def decision(self):
        return evaluate(self.events, self.roster, self.outcomes, self.par)["outcome"]

    def test_complete_fields_can_reach_either_decision(self):
        self.assertEqual(self.decision(), "supports")
        for r in self.outcomes:
            r["stem_status"] = "persisted" if r["stem_status"] == "topkilled" else "topkilled"
        self.assertEqual(self.decision(), "falsifies")

    def test_missing_tag_and_missing_reserve(self):
        self.assertEqual(evaluate(self.events, self.roster, self.outcomes[:-1], self.par)["outcome"], "inconclusive")
        self.assertEqual(evaluate(self.events[:-1], self.roster, self.outcomes, self.par)["outcome"], "inconclusive")

    def test_calendar_and_band_support(self):
        self.outcomes[0]["visit"] = "2031-03-29"
        self.assertEqual(self.decision(), "inconclusive")
        self.outcomes[0]["visit"] = "2031-03-30"
        self.roster[0]["height_m"] = "2.0"
        self.assertEqual(self.decision(), "inconclusive")

    def test_repeat_and_uncertain_endpoint(self):
        self.assertEqual(evaluate(self.events, self.roster, self.outcomes + self.outcomes[:1], self.par)["outcome"],
                         "inconclusive")
        self.outcomes[0]["stem_status"] = "unknown"
        self.assertEqual(self.decision(), "inconclusive")


if __name__ == "__main__":
    unittest.main()
