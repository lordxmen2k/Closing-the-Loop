"""Tests for code/telemetry.py -- run with:
    python3 -m unittest discover -s code/tests -p "test_*.py"
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import telemetry  # noqa: E402


class TestText(unittest.TestCase):
    def test_normalise_and_tokens(self):
        self.assertEqual(telemetry.normalise("  The   Answer "), "the answer")
        self.assertEqual(telemetry.tokens("Hello, world! 2"),
                         ["hello", "world", "2"])

    def test_jaccard_similarity_edges(self):
        self.assertEqual(telemetry.jaccard_similarity(set(), set()), 1.0)
        self.assertEqual(telemetry.jaccard_similarity({"a"}, set()), 0.0)
        self.assertAlmostEqual(
            telemetry.jaccard_similarity({"a", "b"}, {"b", "c"}), 1 / 3)


class TestDiversity(unittest.TestCase):
    def test_identical_and_distinct_unique_ratio(self):
        d = telemetry.diversity(["the same answer"] * 3)
        self.assertAlmostEqual(d["unique_ratio"], 1 / 3)
        self.assertEqual(d["n"], 3)
        d2 = telemetry.diversity(["alpha beta", "gamma delta", "epsilon zeta"])
        self.assertEqual(d2["unique_ratio"], 1.0)

    def test_normalisation_merges_case_and_whitespace(self):
        d = telemetry.diversity(["The  Same", "the same", " THE SAME "])
        self.assertAlmostEqual(d["unique_ratio"], 1 / 3)

    def test_entropy_zero_and_one_bit(self):
        self.assertAlmostEqual(
            telemetry.diversity(["solo"])["entropy_bits"], 0.0)
        self.assertAlmostEqual(
            telemetry.diversity(["alpha", "beta"])["entropy_bits"], 1.0)

    def test_jaccard_distance(self):
        d = telemetry.diversity(["a b", "a c"])
        self.assertAlmostEqual(d["mean_jaccard_distance"], 2 / 3)
        self.assertAlmostEqual(
            telemetry.diversity(["a b", "a b"])["mean_jaccard_distance"], 0.0)
        self.assertAlmostEqual(
            telemetry.diversity(["a b", "c d"])["mean_jaccard_distance"], 1.0)

    def test_edge_empty_single_and_cap(self):
        empty = telemetry.diversity([])
        self.assertEqual(empty["n"], 0)
        self.assertEqual(empty["mean_jaccard_distance"], 0.0)
        self.assertEqual(empty["entropy_bits"], 0.0)
        one = telemetry.diversity(["only one"])
        self.assertEqual(one["mean_jaccard_distance"], 0.0)
        big = [f"w{i} x{i % 3}" for i in range(30)]
        a = telemetry.diversity(big, max_pairs=20)
        b = telemetry.diversity(big, max_pairs=20)
        self.assertEqual(a, b)
        self.assertEqual(
            telemetry.diversity(big, max_pairs=0)["mean_jaccard_distance"],
            0.0)


class TestDuplicateRate(unittest.TestCase):
    def test_duplicated_vs_varied(self):
        duplicated = ["the same line again"] * 5
        varied = ["alpha beta gamma", "delta epsilon zeta", "eta theta iota"]
        self.assertEqual(telemetry.duplicate_rate(duplicated), 1.0)
        self.assertEqual(telemetry.duplicate_rate(varied), 0.0)

    def test_threshold_sensitivity(self):
        samples = ["alpha beta gamma delta", "alpha beta gamma epsilon"]
        self.assertEqual(telemetry.duplicate_rate(samples, threshold=0.7), 0.0)
        self.assertEqual(telemetry.duplicate_rate(samples, threshold=0.5), 1.0)

    def test_edge_fewer_than_two(self):
        self.assertEqual(telemetry.duplicate_rate([]), 0.0)
        self.assertEqual(telemetry.duplicate_rate(["solo"]), 0.0)


class TestBudgetLedger(unittest.TestCase):
    def test_charge_and_remaining(self):
        ledger = telemetry.BudgetLedger()
        ledger.charge(samples=3, tokens_in=10, tokens_out=4, calls=3,
                      gpu_seconds=0.5)
        ledger.charge(samples=2, tokens_in=1, tokens_out=1, calls=1)
        self.assertEqual(ledger.samples, 5)
        self.assertEqual(ledger.tokens_in, 11)
        self.assertEqual(ledger.tokens_out, 5)
        self.assertEqual(ledger.calls, 4)
        self.assertAlmostEqual(ledger.gpu_seconds, 0.5)
        self.assertEqual(ledger.remaining(10), 5)

    def test_cap_refusal_leaves_ledger_unchanged(self):
        ledger = telemetry.BudgetLedger()
        ledger.charge(samples=8, tokens_in=100, tokens_out=40, calls=8,
                      gpu_seconds=1.0, cap=10)
        before = ledger.to_json()
        with self.assertRaises(telemetry.BudgetError):
            ledger.charge(samples=3, tokens_in=9, tokens_out=9, calls=3,
                          gpu_seconds=9.0, cap=10)
        self.assertEqual(ledger.to_json(), before)
        with self.assertRaises(telemetry.BudgetError):
            ledger.evaluation_charge(samples=3, cap=10)
        self.assertEqual(ledger.to_json(), before)
        ledger.charge(samples=2, cap=10)
        self.assertEqual(ledger.remaining(10), 0)

    def test_evaluation_is_separate_and_sums(self):
        ledger = telemetry.BudgetLedger()
        ledger.charge(samples=4, tokens_in=40, tokens_out=10, calls=4,
                      gpu_seconds=2.0)
        ledger.evaluation_charge(samples=1, tokens_in=12, tokens_out=3,
                                 calls=2, gpu_seconds=0.25)
        s = ledger.summary()
        self.assertEqual(s["train"]["samples"], 4)
        self.assertEqual(s["eval"]["samples"], 1)
        self.assertEqual(s["total"]["samples"], 5)
        for key in s["total"]:
            self.assertAlmostEqual(s["train"][key] + s["eval"][key],
                                   s["total"][key])
        self.assertEqual(ledger.eval_calls, 2)
        self.assertEqual(ledger.calls, 6)
        ledger.evaluation_charge(samples=5)
        self.assertEqual(ledger.remaining(10), 0)

    def test_refuse_if_over(self):
        ledger = telemetry.BudgetLedger()
        ledger.charge(samples=5)
        ledger.refuse_if_over(5)
        with self.assertRaises(telemetry.BudgetError):
            ledger.refuse_if_over(4, "training")

    def test_json_round_trip(self):
        ledger = telemetry.BudgetLedger()
        ledger.charge(samples=2, tokens_in=5, tokens_out=3, calls=2,
                      gpu_seconds=0.1)
        ledger.evaluation_charge(samples=1, tokens_in=2, tokens_out=1,
                                 calls=1, gpu_seconds=0.2)
        back = telemetry.BudgetLedger.from_json(ledger.to_json())
        self.assertEqual(back, ledger)
        self.assertEqual(back.summary(), ledger.summary())

    def test_selftest_passes(self):
        self.assertEqual(telemetry.selftest(), 0)


if __name__ == "__main__":
    unittest.main()
