"""Tests for code/selfplay.py -- run with:
    python3 -m unittest discover -s code/tests -p "test_*.py"
"""
import pathlib
import random
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import selfplay  # noqa: E402


class TestRoles(unittest.TestCase):
    def test_questioner_builds_a_sum_of_the_requested_difficulty(self):
        q = selfplay.questioner(random.Random(1), 3)
        self.assertEqual(q.difficulty, 3)
        self.assertEqual(q.text.count("+"), 2)
        terms = [int(t) for t in q.text.split("+")]
        self.assertEqual(q.gold, str(sum(terms)))

    def test_questioner_clamps_difficulty_to_at_least_one(self):
        q = selfplay.questioner(random.Random(2), 0)
        self.assertEqual(q.difficulty, 1)
        self.assertEqual(q.text, q.gold)

    def test_responder_uses_skill_and_verifier_checks_exact_value(self):
        q = selfplay.Question("3 + 5", "8", 2)
        self.assertEqual(selfplay.responder(q, {2: 1.0}, random.Random(3)), "8")
        self.assertTrue(selfplay.verifier(q, " 8 "))
        never = selfplay.responder(q, {2: 0.0}, random.Random(3))
        self.assertNotEqual(never, "8")
        self.assertFalse(selfplay.verifier(q, never))


class TestCalibrate(unittest.TestCase):
    def test_calibrate_avoids_extremes(self):
        difficulty, rate, status = selfplay.calibrate({1: 1.0, 2: 0.45, 3: 0.0})
        self.assertEqual(difficulty, 2)
        self.assertEqual(status, "kept")
        self.assertTrue(0.0 < rate < 1.0)

    def test_calibrate_statuses(self):
        self.assertEqual(selfplay.calibrate({1: 0.95})[2], "too easy")
        self.assertEqual(selfplay.calibrate({1: 0.05})[2], "too hard")

    def test_calibrate_empty_rates_raises(self):
        with self.assertRaises(ValueError):
            selfplay.calibrate({})


class TestNovelty(unittest.TestCase):
    def test_near_duplicate_rejected_and_fresh_kept(self):
        seen = [selfplay.Question("3 + 5", "8", 2)]
        planted = selfplay.Question("5 + 3", "8", 2)
        fresh = selfplay.Question("2 + 4", "6", 2)
        kept, rejected = selfplay.novelty_filter([planted, fresh], seen)
        self.assertEqual(kept, [fresh])
        self.assertEqual(rejected, 1)

    def test_empty_seen_keeps_everything(self):
        questions = [selfplay.Question("1 + 1", "2", 2),
                     selfplay.Question("1 + 1", "2", 2)]
        kept, rejected = selfplay.novelty_filter(questions, [])
        self.assertEqual(len(kept), 2)
        self.assertEqual(rejected, 0)

    def test_duplicate_fraction_edge_cases(self):
        self.assertEqual(selfplay.duplicate_fraction([]), 0.0)
        pool = [selfplay.Question("3 + 5", "8", 2),
                selfplay.Question("5 + 3", "8", 2)]
        self.assertEqual(selfplay.duplicate_fraction(pool), 0.5)


class TestLoop(unittest.TestCase):
    def test_loop_raises_solve_rate_on_calibrated_band(self):
        skill = dict(selfplay.DEFAULT_SKILL)
        difficulty = selfplay.calibrate(skill)[0]
        before = skill[difficulty]
        records = selfplay.selfplay(12, random.Random(5), novelty=True,
                                    skill=skill)
        self.assertGreater(skill[difficulty], before)
        self.assertEqual(len(records), 12)
        for r in records:
            self.assertTrue(0.0 <= r["solve_rate"] <= 1.0)
            self.assertTrue(0.0 <= r["rejection_rate"] <= 1.0)

    def test_novelty_filtering_beats_the_saturating_pool(self):
        plain = selfplay.selfplay(10, random.Random(4), novelty=False)
        filtered = selfplay.selfplay(10, random.Random(4), novelty=True)
        self.assertEqual(plain[-1]["rejection_rate"], 0.0)
        self.assertGreater(plain[-1]["pool_duplicate_rate"],
                           filtered[-1]["pool_duplicate_rate"])
        self.assertEqual(filtered[-1]["pool_duplicate_rate"], 0.0)
        self.assertGreater(filtered[-1]["rejection_rate"], 0.0)

    def test_same_seed_same_history(self):
        a = selfplay.selfplay(8, random.Random(9))
        b = selfplay.selfplay(8, random.Random(9))
        self.assertEqual(a, b)

    def test_skill_stays_inside_the_open_interval(self):
        skill = {1: 0.999, 2: 0.001}
        for _ in range(6):
            difficulty, rate, _ = selfplay.calibrate(skill)
            self.assertTrue(0.0 < rate < 1.0)
            for correct in (True, False):
                value = selfplay.update_skill(skill, difficulty,
                                              correct=correct, lr=0.9)
                self.assertTrue(0.02 <= value <= 0.98)


if __name__ == "__main__":
    unittest.main()
