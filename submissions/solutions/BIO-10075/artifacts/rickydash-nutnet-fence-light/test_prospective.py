"""Constructed records exercise the future field scorer and its coverage rules."""
import json
import unittest

from prospective import ROOT, evaluate


class TestProspective(unittest.TestCase):
    def setUp(self):
        self.coefs = json.loads((ROOT / "results/scores.json").read_text())["frozen"]
        self.archive = {"cdcr.us"}
        self.reg, self.obs = [], []
        for s in range(8):
            for b in range(3):
                base = {"site": f"new{s}", "block": str(b)}
                self.reg.append(dict(**base, open_plot="o", fenced_plot="f", baseline_year="2032"))
                for arm, plot in (("NPK", "o"), ("NPK+Fence", "f")):
                    for t in (0, 1, 5):
                        self.obs.append(dict(**base, plot=plot, trt=arm, year=str(2032+t), year_trt=str(t),
                            rich="5", proportion_par="0.8" if plot == "f" and t == 1 else "0.2"))

    def outcome(self):
        return evaluate(self.reg, self.obs, self.coefs, self.archive)["outcome"]

    def test_both_decisions_with_frozen_models(self):
        self.assertEqual(self.outcome(), "supports")
        for r in self.obs:
            if r["trt"] == "NPK+Fence" and r["year_trt"] == "5":
                r["rich"] = "3"
        self.assertEqual(self.outcome(), "falsifies")

    def test_unregistered_and_missing_visits(self):
        self.assertEqual(evaluate(self.reg, self.obs[:-1], self.coefs, self.archive)["outcome"], "inconclusive")
        self.obs.append(dict(self.obs[0]))
        self.assertEqual(self.outcome(), "inconclusive")

    def test_missing_light_or_existing_site(self):
        self.obs[0]["proportion_par"] = "nan"
        self.assertEqual(self.outcome(), "inconclusive")
        self.obs[0]["proportion_par"] = "0.3"
        self.archive.add("new0")
        self.assertEqual(self.outcome(), "inconclusive")

    def test_register_enough_pairs_and_require_calendar(self):
        self.assertEqual(evaluate(self.reg[:-1], self.obs[:-6], self.coefs, self.archive)["outcome"], "inconclusive")
        self.obs[0]["year"] = "2031"
        self.assertEqual(self.outcome(), "inconclusive")


if __name__ == "__main__":
    unittest.main()
