"""Tests for code/grpo.py -- run with:
    python3 -m unittest discover -s code/tests -p "test_*.py"
"""
import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import grpo  # noqa: E402


class TestGroupAdvantages(unittest.TestCase):
    def test_matches_the_hand_computed_group(self):
        adv = grpo.group_advantages([1.0, 0.0, 0.0, 0.0])
        std = math.sqrt(0.1875)
        self.assertAlmostEqual(adv[0], 0.75 / std, places=4)
        self.assertAlmostEqual(adv[0], 1.73205, places=4)
        self.assertAlmostEqual(adv[1], -0.57735, places=4)
        self.assertAlmostEqual(sum(adv), 0.0, places=9)

    def test_zero_variance_group_returns_zeros(self):
        self.assertEqual(grpo.group_advantages([0.5, 0.5, 0.5]), [0.0, 0.0, 0.0])
        self.assertEqual(grpo.group_advantages([0.0, 0.0]), [0.0, 0.0])

    def test_single_element_group_has_no_advantage(self):
        self.assertEqual(grpo.group_advantages([1.0]), [0.0])

    def test_empty_group_raises(self):
        with self.assertRaises(ValueError):
            grpo.group_advantages([])


class TestClippedSurrogate(unittest.TestCase):
    def test_inside_the_range_is_ratio_times_advantage(self):
        self.assertAlmostEqual(grpo.clipped_surrogate(1.1, 2.0), 2.2)
        self.assertAlmostEqual(grpo.clipped_surrogate(0.9, -2.0), -1.8)

    def test_stops_growing_above_the_clip_range(self):
        capped = grpo.clipped_surrogate(1.2, 1.0)
        self.assertAlmostEqual(capped, 1.2)
        self.assertAlmostEqual(grpo.clipped_surrogate(5.0, 1.0), capped)

    def test_negative_advantage_stops_shrinking_below_the_clip_range(self):
        capped = grpo.clipped_surrogate(0.8, -1.0)
        self.assertAlmostEqual(capped, -0.8)
        self.assertAlmostEqual(grpo.clipped_surrogate(0.1, -1.0), capped)

    def test_negative_advantage_keeps_the_pessimistic_branch(self):
        self.assertAlmostEqual(grpo.clipped_surrogate(3.0, -1.0), -3.0)


class TestKlK3(unittest.TestCase):
    def test_zero_at_equal_log_probs(self):
        self.assertEqual(grpo.kl_k3(-1.0, -1.0), 0.0)

    def test_positive_for_a_mismatch(self):
        self.assertGreater(grpo.kl_k3(-2.0, -1.0), 0.0)
        self.assertGreater(grpo.kl_k3(-0.5, -1.0), 0.0)

    def test_clamped_so_it_cannot_overflow(self):
        self.assertTrue(math.isfinite(grpo.kl_k3(-1e6, 1e6)))
        self.assertTrue(math.isfinite(grpo.kl_k3(1e6, -1e6)))


class TestGrpoLoss(unittest.TestCase):
    def test_ratio_one_beta_zero_is_minus_the_mean_advantage(self):
        out = grpo.grpo_loss([-1.0] * 3, [-1.0] * 3, [-1.0] * 3,
                             [2.0, -1.0, 0.5], beta=0.0)
        self.assertAlmostEqual(out["surrogate"], 0.5)
        self.assertAlmostEqual(out["loss"], -0.5)
        self.assertAlmostEqual(out["kl"], 0.0)

    def test_beta_adds_the_mean_k3_kl(self):
        old = [-1.0, -2.0]
        new = [-0.5, -2.0]
        ref = [-1.0, -1.0]
        out = grpo.grpo_loss(old, new, ref, [1.0, 1.0], beta=0.25)
        kl = (grpo.kl_k3(-0.5, -1.0) + grpo.kl_k3(-2.0, -1.0)) / 2
        self.assertAlmostEqual(out["kl"], kl)
        self.assertAlmostEqual(out["loss"], -out["surrogate"] + 0.25 * out["kl"])

    def test_ratio_away_from_one_is_clipped(self):
        out = grpo.grpo_loss([-1.0], [0.5], [-1.0], [1.0], clip=0.2)
        self.assertAlmostEqual(out["surrogate"], 1.2)

    def test_mismatched_lengths_raise(self):
        with self.assertRaises(ValueError):
            grpo.grpo_loss([-1.0], [-1.0, -2.0], [-1.0], [1.0])

    def test_empty_batch_raises(self):
        with self.assertRaises(ValueError):
            grpo.grpo_loss([], [], [], [])


class TestSoftmax(unittest.TestCase):
    def test_sums_to_one_and_is_stable(self):
        probs = grpo.softmax([1000.0, 1000.0, 1000.0, 1000.0])
        self.assertAlmostEqual(sum(probs), 1.0)
        self.assertTrue(all(abs(p - 0.25) < 1e-12 for p in probs))


class TestToyTrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = grpo.toy_train()
        cls.penalised = grpo.toy_train(beta=1.0)

    def test_records_every_step_with_the_expected_keys(self):
        self.assertEqual(len(self.base), 200)
        self.assertEqual([r["step"] for r in self.base[:3]], [0, 1, 2])
        self.assertEqual(set(self.base[0]), {"step", "reward", "loss", "kl", "ratio_dev"})

    def test_every_recorded_loss_and_kl_is_finite(self):
        self.assertTrue(all(math.isfinite(r["loss"]) for r in self.base))
        self.assertTrue(all(math.isfinite(r["kl"]) for r in self.penalised))

    def test_reward_rises_above_nine_tenths(self):
        first = self.base[0]["reward"]
        tail = sum(r["reward"] for r in self.base[-25:]) / 25
        self.assertLess(first, 0.5)
        self.assertGreater(tail, 0.9)
        self.assertTrue(all(0.0 <= r["reward"] <= 1.0 for r in self.base))

    def test_beta_keeps_kl_far_below_the_unpenalised_run(self):
        kl_base = sum(r["kl"] for r in self.base[-25:]) / 25
        kl_beta = sum(r["kl"] for r in self.penalised[-25:]) / 25
        self.assertGreater(kl_base, 0.0)
        self.assertGreaterEqual(kl_beta, 0.0)
        self.assertLess(kl_beta, 0.5 * kl_base)

    def test_ratio_drift_is_recorded_after_the_update(self):
        self.assertTrue(all(0.0 <= r["ratio_dev"] < 1.0 for r in self.base))
        self.assertTrue(any(r["ratio_dev"] > 0.0 for r in self.base))

    def test_same_seed_same_history_and_other_seed_differs(self):
        self.assertEqual(grpo.toy_train(steps=10, seed=3),
                         grpo.toy_train(steps=10, seed=3))
        self.assertNotEqual(grpo.toy_train(steps=10, seed=3),
                            grpo.toy_train(steps=10, seed=4))

    def test_small_run_can_switch_the_kl_term_off(self):
        off = grpo.toy_train(steps=5, beta=0.0)
        self.assertTrue(all(r["kl"] >= 0.0 for r in off))


if __name__ == "__main__":
    unittest.main()
