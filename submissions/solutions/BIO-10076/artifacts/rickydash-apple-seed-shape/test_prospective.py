import itertools
import unittest
from prospective import evaluate, group


def future_panel(difference):
    orchards = ["one", "two", "three", "four"]
    rows = []
    for o in orchards:
        for i in range(10):
            for k, pattern in enumerate(["11100", "10101"]):
                rows.append(
                    {
                        "orchard": o,
                        "tree": str(i // 2),
                        "fruit": f"{k}-{i}",
                        "status": "measured",
                        "carpels": pattern,
                        "height_ratio": str(0.90 + k * difference),
                    }
                )
    registry = {
        "orchards": orchards,
        "fruit": [{key: r[key] for key in ("orchard", "tree", "fruit")} for r in rows],
    }
    return registry, rows


class FutureTest(unittest.TestCase):
    def test_two_topologies(self):
        counts = {"C": 0, "F": 0, None: 0}
        for bits in itertools.product("01", repeat=5):
            s = "".join(bits)
            counts[group(s)] += 1
            self.assertEqual(group(s), group(s[1:] + s[:1]))
            self.assertEqual(group(s), group(s[::-1]))
        self.assertEqual(counts, {"C": 5, "F": 5, None: 22})

    def test_cutoff(self):
        self.assertEqual(evaluate(*future_panel(0.01))["status"], "meets_prediction")
        self.assertEqual(evaluate(*future_panel(0.009))["status"], "falsified")

    def test_incomplete(self):
        registry, rows = future_panel(0.03)
        self.assertEqual(evaluate(registry, rows[:-1])["status"], "inconclusive")
        rows[0]["status"] = "anatomically_unscorable"
        self.assertEqual(evaluate(registry, rows)["status"], "inconclusive")

    def test_ids(self):
        registry, rows = future_panel(0.02)
        with self.assertRaises(ValueError):
            evaluate(registry, rows + [rows[0]])


if __name__ == "__main__":
    unittest.main()
