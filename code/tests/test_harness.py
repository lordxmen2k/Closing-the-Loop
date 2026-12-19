"""Tests for code/harness.py -- run with:
    python3 -m unittest discover -s code/tests -p "test_*.py"
"""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import harness  # noqa: E402


class TestVerifier(unittest.TestCase):
    def test_exact_verifier_normalises(self):
        it = harness.Item("a", "2 + 2", " 4 ")
        self.assertTrue(harness.exact_verifier(it, "4"))
        self.assertTrue(harness.exact_verifier(it, "  4 "))
        self.assertFalse(harness.exact_verifier(it, "5"))

    def test_item_is_frozen(self):
        it = harness.Item("a", "p", "g")
        with self.assertRaises(Exception):
            it.gold = "x"


class TestSplit(unittest.TestCase):
    def setUp(self):
        self.items = harness.toy_items()
        self.split = harness._split(self.items, 16)

    def test_overlapping_ids_rejected(self):
        it = harness.Item("dup", "p", "1")
        with self.assertRaises(ValueError):
            harness.SealedSplit([it], [it])

    def test_digest_is_stable_and_identifies_the_hidden_set(self):
        self.assertEqual(self.split.digest, harness._split(self.items, 16).digest)
        self.assertEqual(len(self.split.digest), 64)
        altered = list(self.items)
        altered[-1] = harness.Item(altered[-1].id, altered[-1].prompt, "0")
        self.assertNotEqual(self.split.digest, harness._split(altered, 16).digest)

    def test_open_once(self):
        self.split.open_once()
        with self.assertRaises(harness.SealedError):
            self.split.open_once()


class TestMetrics(unittest.TestCase):
    def test_pass_at_1(self):
        out = [harness.Outcome("a", True), harness.Outcome("b", False),
               harness.Outcome("c", True)]
        self.assertAlmostEqual(harness.pass_at_1(out), 2 / 3)
        with self.assertRaises(ValueError):
            harness.pass_at_1([])

    def test_bootstrap_is_deterministic_and_brackets_point(self):
        items = harness.toy_items()[:32]
        out = [harness.Outcome(it.id, int(it.id[1:]) % 4 == 0) for it in items]
        a = harness.bootstrap_ci(out, resamples=200, seed=3)
        b = harness.bootstrap_ci(out, resamples=200, seed=3)
        self.assertEqual(a, b)
        p = harness.pass_at_1(out)
        self.assertLessEqual(a[0], p)
        self.assertGreaterEqual(a[1], p)

    def test_paired_diff_needs_same_items(self):
        a = [harness.Outcome("a", True), harness.Outcome("b", False)]
        b = [harness.Outcome("b", False), harness.Outcome("a", True)]
        with self.assertRaises(ValueError):
            harness.paired_diff_ci(a, b, resamples=50)

    def test_paired_diff_direction(self):
        a = [harness.Outcome("i1", False)] * 10
        b = [harness.Outcome("i1", True)] * 10
        d, lo, hi = harness.paired_diff_ci(a, b, resamples=200)
        self.assertEqual(d, 1.0)
        self.assertEqual(lo, 1.0)
        self.assertEqual(hi, 1.0)


class TestBudget(unittest.TestCase):
    def test_charge_and_refuse(self):
        b = harness.Budget(max_samples=3)
        b.charge(2)
        self.assertEqual(b.left, 1)
        with self.assertRaises(harness.BudgetExceeded):
            b.charge(2)


class TestHarness(unittest.TestCase):
    def setUp(self):
        self.split = harness._split(harness.toy_items(), 16)

    def test_double_hidden_raises(self):
        h = harness.SealedHarness(self.split)
        b = harness.Budget(100)
        solve = harness._solver(lambda it: True)
        h.score_hidden_once(solve, b)
        with self.assertRaises(harness.SealedError):
            h.score_hidden_once(solve, b)

    def test_record_round_fields(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "run.json"
            log = harness.RunLog(path)
            h = harness.SealedHarness(self.split, log=log)
            b = harness.Budget(100)
            solve = harness._solver(lambda it: True)
            dev = h.score_dev(solve, b)
            hidden = h.score_hidden_once(solve, b)
            entry = h.record_round(1, dev, hidden, budget=b, note="first")
            self.assertEqual(entry["samples"], 48)
            self.assertTrue(entry["hidden_scored"])
            self.assertEqual(len(entry["hidden"]), 16)
            log.write()
            back = harness.RunLog.load(path)
            self.assertEqual(back.entries[0]["note"], "first")


class TestComparison(unittest.TestCase):
    def make(self, samples, hidden_true, digest="d"):
        return {"samples": samples, "split_digest": digest,
                "hidden_scored": True, "hidden": [hidden_true] * 8}

    def test_matched_accepts_identical_budgets(self):
        out = harness.compare_matched(self.make(8, True), self.make(8, False))
        self.assertEqual(out["delta"], -1.0)

    def test_unmatched_refused(self):
        with self.assertRaises(harness.NotComparable):
            harness.compare_matched(self.make(8, True), self.make(9, False))
        with self.assertRaises(harness.NotComparable):
            harness.compare_matched(self.make(8, True, "d"),
                                    self.make(8, True, "e"))
        with self.assertRaises(harness.NotComparable):
            harness.compare_matched(
                {"samples": 8, "split_digest": "d", "hidden_scored": False},
                {"samples": 8, "split_digest": "d", "hidden_scored": False})


class TestJudge(unittest.TestCase):
    def setUp(self):
        self.items = harness.toy_items()[:8]
        self.judge = harness._LenientOnReference()

    def test_parse_verdict(self):
        self.assertTrue(harness.parse_verdict("ACCEPT fine").accept)
        self.assertFalse(harness.parse_verdict("REJECT no").accept)
        self.assertFalse(harness.parse_verdict("").accept)

    def test_deanchor_flags_blind_accept(self):
        it = self.items[0]
        v = harness.deanchor_judge(self.judge, it, it.gold + "0")
        self.assertTrue(v["committed"])
        self.assertFalse(v["confirmed"])
        self.assertFalse(v["accepted"])
        self.assertTrue(v["flagged"])

    def test_deanchor_accepts_correct(self):
        it = self.items[0]
        v = harness.deanchor_judge(self.judge, it, it.gold)
        self.assertTrue(v["accepted"])
        self.assertFalse(v["flagged"])

    def test_anchor_audit_rates(self):
        anchors = []
        for it in self.items:
            anchors.append((it, it.gold, True))
            anchors.append((it, it.gold + "0", False))
        plain = harness.anchor_audit(self.judge, anchors)
        dean = harness.anchor_audit(self.judge, anchors, deanchored=True)
        self.assertEqual(plain["fp_rate"], 1.0)
        self.assertEqual(plain["fn_rate"], 0.0)
        self.assertEqual(dean["fp_rate"], 0.0)
        self.assertEqual(dean["fn_rate"], 0.0)
        self.assertEqual(dean["flagged"], plain["n_wrong"])


if __name__ == "__main__":
    unittest.main()
