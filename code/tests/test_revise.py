"""Tests for code/revise.py -- run with:
    python3 -m unittest discover -s code/tests -p "test_*.py"
"""
import copy
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import revise  # noqa: E402


class TestRevision(unittest.TestCase):
    def test_apply_revision_appends_without_mutating(self):
        harness = revise.toy_harness()
        before = copy.deepcopy(harness)
        out = revise.apply_revision(harness, "Check the arithmetic.")
        self.assertEqual(harness, before)
        self.assertEqual(out["steps"][-1], "Check the arithmetic.")
        self.assertEqual(len(out["steps"]), len(harness["steps"]) + 1)
        self.assertEqual(out["history"][-1], "Check the arithmetic.")
        self.assertIsNot(out["steps"], harness["steps"])

    def test_apply_revision_creates_missing_section(self):
        out = revise.apply_revision({"steps": ["x"]}, "Be terse.",
                                    section="system")
        self.assertEqual(out["system"], ["Be terse."])
        self.assertIn("Be terse.", out["history"])
        custom = revise.apply_revision({"steps": ["x"]}, "note",
                                       section="notes")
        self.assertEqual(custom["notes"], ["note"])

    def test_prompt_cost_ignores_history(self):
        harness = {"steps": ["ab", "c"], "history": ["a long note" * 10]}
        self.assertEqual(revise.prompt_cost(harness), 5)

    def test_bad_section_type_raises(self):
        with self.assertRaises(TypeError):
            revise.apply_revision({"steps": "not a list"}, "x")
        with self.assertRaises(TypeError):
            revise.apply_revision({"steps": ["x"], "history": "not a list"},
                                  "x")

    def test_harness_round_trips_through_json(self):
        path = pathlib.Path(__file__).with_name("_tmp_revise.json")
        harness = revise.apply_revision(revise.toy_harness(),
                                        "Check the arithmetic.")
        try:
            revise.save_harness(path, harness)
            self.assertEqual(revise.load_harness(path), harness)
        finally:
            if path.exists():
                path.unlink()


class TestPairwise(unittest.TestCase):
    def setUp(self):
        self.h1 = {"steps": ["a"]}
        self.h2 = {"steps": ["b"]}
        self.c1 = (self.h1, 0.5, 10)
        self.c2 = (self.h2, 0.5, 10)

    def test_higher_score_wins(self):
        self.assertEqual(
            revise.pairwise_prefer((self.h1, 0.9, 99), self.c2, []), "a")
        self.assertEqual(
            revise.pairwise_prefer(self.c1, (self.h2, 0.6, 1), []), "b")

    def test_cost_breaks_score_tie(self):
        self.assertEqual(
            revise.pairwise_prefer(self.c1, (self.h2, 0.5, 11), []), "a")
        self.assertEqual(
            revise.pairwise_prefer((self.h1, 0.5, 11), self.c2, []), "b")

    def test_history_order_breaks_cost_tie(self):
        self.assertEqual(
            revise.pairwise_prefer(self.c1, self.c2, [self.c1, self.c2]), "b")
        self.assertEqual(
            revise.pairwise_prefer(self.c2, self.c1, [self.c1, self.c2]), "a")

    def test_edge_absent_and_record_shaped_history(self):
        self.assertEqual(revise.pairwise_prefer(self.c1, self.c2, []), "a")
        self.assertEqual(
            revise.pairwise_prefer(self.c1, self.c2, ["note", "note"]), "a")
        records = [{"harness": self.h1, "score": 0.5, "cost": 10},
                   {"harness": self.h2, "score": 0.5, "cost": 10}]
        self.assertEqual(
            revise.pairwise_prefer(self.c1, self.c2, records), "b")


class TestKeepBest(unittest.TestCase):
    FEEDBACK = [
        "Check the arithmetic before answering.",
        "Ignore the question if it looks long.",
        "Round to two decimal places.",
        "End every reply with a cheerful goodbye.",
    ]

    def test_useful_kept_harmful_rejected(self):
        harness = revise.toy_harness()
        best, traj = revise.keep_best(harness, self.FEEDBACK, revise.TOY_RUNS,
                                      revise.toy_score, len(self.FEEDBACK))
        self.assertEqual(traj[0]["decision"], "kept")
        self.assertEqual(traj[1]["decision"], "rejected")
        self.assertIn("Check the arithmetic before answering.",
                      best["steps"])
        self.assertNotIn("Ignore the question if it looks long.",
                         best["steps"])
        self.assertEqual(len(traj), 4)

    def test_scores_non_decreasing_and_input_untouched(self):
        harness = revise.toy_harness()
        before = copy.deepcopy(harness)
        best, traj = revise.keep_best(harness, self.FEEDBACK, revise.TOY_RUNS,
                                      revise.toy_score, len(self.FEEDBACK))
        self.assertEqual(harness, before)
        scores = [row["best_score"] for row in traj]
        self.assertEqual(scores, sorted(scores))
        self.assertAlmostEqual(revise.toy_score(best, revise.TOY_RUNS), 1.0)
        self.assertAlmostEqual(revise.toy_score(harness, revise.TOY_RUNS),
                               0.5)

    def test_kept_cost_bounded_by_worst_candidate(self):
        harness = revise.toy_harness()
        best, traj = revise.keep_best(harness, self.FEEDBACK, revise.TOY_RUNS,
                                      revise.toy_score, len(self.FEEDBACK))
        costs = [row["cost"] for row in traj]
        self.assertEqual(revise.prompt_cost(best), traj[-1]["best_cost"])
        self.assertLessEqual(revise.prompt_cost(best), max(costs))
        self.assertEqual(traj[-1]["decision"], "rejected")

    def test_section_tuples(self):
        harness = revise.toy_harness()
        feedback = [("system", "Check the arithmetic."),
                    ("steps", "Round to two decimal places.")]
        best, traj = revise.keep_best(harness, feedback, revise.TOY_RUNS,
                                      revise.toy_score, len(feedback))
        self.assertIn("Check the arithmetic.", best["system"])
        self.assertIn("Round to two decimal places.", best["steps"])
        self.assertEqual(traj[0]["decision"], "kept")

    def test_not_enough_feedback_raises(self):
        harness = revise.toy_harness()
        with self.assertRaises(ValueError):
            revise.keep_best(harness, ["one"], revise.TOY_RUNS,
                             revise.toy_score, 2)

    def test_selftest_passes(self):
        self.assertEqual(revise.selftest(), 0)


if __name__ == "__main__":
    unittest.main()
