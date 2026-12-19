"""Tests for code/evolve.py -- run with:
    python3 -m unittest discover -s code/tests -p "test_*.py"
"""
import pathlib
import random
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import evolve  # noqa: E402


class TestMutate(unittest.TestCase):
    def test_mutate_always_compiles_over_a_long_walk(self):
        rng = random.Random(3)
        program = "a+b"
        for _ in range(250):
            program = evolve.mutate(program, rng)
            compile(program, "<mutant>", "eval")
            self.assertIsInstance(program, str)
            self.assertLessEqual(len(program), 80)

    def test_mutate_is_deterministic_from_the_rng(self):
        a = evolve.mutate("a*b+a", random.Random(7))
        b = evolve.mutate("a*b+a", random.Random(7))
        self.assertEqual(a, b)

    def test_mutate_respects_a_small_length_cap(self):
        for seed in range(10):
            out = evolve.mutate("a+b", random.Random(seed), max_len=4)
            self.assertLessEqual(len(out), 4)
            compile(out, "<mutant>", "eval")

    def test_mutate_leaves_an_empty_program_alone(self):
        self.assertEqual(evolve.mutate("", random.Random(1)), "")


class TestEvaluate(unittest.TestCase):
    cases = [evolve.Case({"a": 2.0, "b": 3.0}, 8.0),
             evolve.Case({"a": 4.0, "b": 5.0}, 24.0)]

    def test_scores_correct_and_wrong(self):
        right = evolve.evaluate("a*b+a", self.cases)
        wrong = evolve.evaluate("a+b", self.cases)
        self.assertEqual(right.score, 1.0)
        self.assertTrue(right.ok)
        self.assertEqual(wrong.score, 0.0)
        self.assertTrue(wrong.ok)

    def test_over_long_program_rejected(self):
        res = evolve.evaluate("a" * 260, self.cases)
        self.assertFalse(res.ok)
        self.assertEqual(res.score, 0.0)
        self.assertEqual(res.error, "too long")

    def test_syntax_error_rejected(self):
        res = evolve.evaluate("a *", self.cases)
        self.assertFalse(res.ok)
        self.assertEqual(res.score, 0.0)
        self.assertIn("syntax", res.error)

    def test_division_by_zero_scores_zero_with_error(self):
        res = evolve.evaluate("1/0", self.cases)
        self.assertEqual(res.score, 0.0)
        self.assertEqual(res.error, "ZeroDivisionError")

    def test_restricted_import_is_refused_or_times_out_quickly(self):
        start = time.perf_counter()
        res = evolve.evaluate('__import__("time").sleep(5)', self.cases,
                              timeout=0.5)
        elapsed = time.perf_counter() - start
        self.assertEqual(res.score, 0.0)
        self.assertTrue(res.error)
        self.assertLess(elapsed, 2.5)


class TestArchive(unittest.TestCase):
    def test_one_entry_per_cell_and_best_kept(self):
        archive = evolve.Archive()
        archive.insert("a+b", 0.5, evolve.descriptor("a+b"))
        archive.insert("b+a", 0.9, evolve.descriptor("a+b"))
        archive.insert("c+d", 0.1, evolve.descriptor("a+b"))
        self.assertEqual(archive.occupancy(), 1)
        self.assertEqual(archive.best(), ("b+a", 0.9))

    def test_descriptor_is_clipped_to_the_grid(self):
        archive = evolve.Archive(width=2, height=2)
        archive.insert("a+b", 1.0, (7, 9))
        self.assertEqual(list(archive.store), [(1, 1)])

    def test_occupancy_never_exceeds_grid_and_parent_is_stored(self):
        archive = evolve.Archive()
        for k in range(40):
            archive.insert("a" * (k + 1), k / 40.0, (k % 4, k))
        self.assertLessEqual(archive.occupancy(),
                             archive.width * archive.height)
        stored = {program for program, _ in archive.store.values()}
        rng = random.Random(5)
        for _ in range(20):
            self.assertIn(archive.sample_parent(rng), stored)

    def test_empty_archive_raises(self):
        with self.assertRaises(ValueError):
            evolve.Archive().best()
        with self.assertRaises(ValueError):
            evolve.Archive().sample_parent(random.Random(1))


class TestEvolve(unittest.TestCase):
    def test_reaches_the_target_function_from_a_plus_b(self):
        history = evolve.evolve(evolve.TARGET_CASES, "a+b", 40,
                                random.Random(11), timeout=2.0)
        self.assertEqual(len(history), 40)
        self.assertEqual(history[-1]["best"], 1.0)
        self.assertEqual(
            evolve.evaluate(history[-1]["best_program"],
                            evolve.TARGET_CASES).score, 1.0)
        self.assertTrue(all(history[i]["best"] >= history[i - 1]["best"]
                            for i in range(1, len(history))))
        self.assertLessEqual(history[-1]["occupancy"], 16)

    def test_small_run_is_deterministic(self):
        a = evolve.evolve(evolve.TARGET_CASES, "a+b", 6, random.Random(2),
                          timeout=2.0)
        b = evolve.evolve(evolve.TARGET_CASES, "a+b", 6, random.Random(2),
                          timeout=2.0)
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
