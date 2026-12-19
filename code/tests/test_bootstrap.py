"""Tests for code/bootstrap.py -- run with:
    python3 -m unittest discover -s code/tests -p "test_*.py"
"""
import pathlib
import random
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import bootstrap  # noqa: E402


class TestNormalise(unittest.TestCase):
    def test_collapses_whitespace_and_case(self):
        self.assertEqual(bootstrap.normalise("  Two   WOrds\tAnd\nMore "),
                         "two words and more")

    def test_blank_string_is_empty(self):
        self.assertEqual(bootstrap.normalise("   \n\t "), "")


class TestDedupe(unittest.TestCase):
    def test_keeps_first_occurrence_of_each_normalised_candidate(self):
        kept, dropped = bootstrap.dedupe(["B", "a", " b ", "A", "c"])
        self.assertEqual(kept, ["b", "a", "c"])
        self.assertEqual(dropped, 2)

    def test_empty_input(self):
        self.assertEqual(bootstrap.dedupe([]), ([], 0))

    def test_all_duplicates_keeps_one(self):
        kept, dropped = bootstrap.dedupe(["7", "7", " 7 "])
        self.assertEqual(kept, ["7"])
        self.assertEqual(dropped, 2)

    def test_planted_duplicate_block(self):
        base = ["1", "2", "3", "4"]
        kept, dropped = bootstrap.dedupe(base + [f" {b.upper()} " for b in base])
        self.assertEqual(kept, base)
        self.assertEqual(dropped, 4)
        self.assertEqual(dropped, 8 - len(kept))


class TestToyTask(unittest.TestCase):
    def test_exact_verifier_normalises_and_compares_gold(self):
        item = bootstrap.Item("q", 1, 4)
        self.assertTrue(bootstrap.exact_verifier(item, "4"))
        self.assertTrue(bootstrap.exact_verifier(item, " 4 "))
        self.assertFalse(bootstrap.exact_verifier(item, "5"))

    def test_toy_table_has_one_gold_among_four_candidates(self):
        items = bootstrap.toy_items(3)
        table = bootstrap.toy_table(items)
        for item in items:
            row = table[item.prompt]
            self.assertEqual(len(row), 4)
            self.assertIn(str(item.gold), row)
            self.assertEqual(sum(row.values()), 4)

    def test_table_policy_draws_only_from_the_row(self):
        items = bootstrap.toy_items(2)
        table = bootstrap.toy_table(items)
        policy = bootstrap.table_policy(table, random.Random(0))
        for item in items:
            for _ in range(20):
                self.assertIn(policy(item), table[item.prompt])

    def test_table_policy_is_repeatable_from_the_seed(self):
        items = bootstrap.toy_items(3)
        table = bootstrap.toy_table(items)
        a = bootstrap.table_policy(table, random.Random(5))
        b = bootstrap.table_policy(table, random.Random(5))
        self.assertEqual([a(it) for it in items] * 5, [b(it) for it in items] * 5)


class TestSampleRound(unittest.TestCase):
    def test_charges_samples_per_prompt_times_items(self):
        items = bootstrap.toy_items(3)
        table = bootstrap.toy_table(items)
        policy = bootstrap.table_policy(table, random.Random(0))
        accepted, n_sampled = bootstrap.sample_round(
            policy, items, bootstrap.exact_verifier, 5, random.Random(1))
        self.assertEqual(n_sampled, 15)
        for item, answer in accepted:
            self.assertTrue(bootstrap.exact_verifier(item, answer))

    def test_only_verified_candidates_are_kept(self):
        items = bootstrap.toy_items(3)
        accepted, n_sampled = bootstrap.sample_round(
            lambda item: "wrong", items, bootstrap.exact_verifier, 4,
            random.Random(0))
        self.assertEqual(accepted, [])
        self.assertEqual(n_sampled, 12)

    def test_same_seed_gives_the_same_round(self):
        items = bootstrap.toy_items(3)
        table = bootstrap.toy_table(items)
        a, n_a = bootstrap.sample_round(
            bootstrap.table_policy(table, random.Random(2)), items,
            bootstrap.exact_verifier, 4, random.Random(9))
        b, n_b = bootstrap.sample_round(
            bootstrap.table_policy(table, random.Random(2)), items,
            bootstrap.exact_verifier, 4, random.Random(9))
        self.assertEqual((a, n_a), (b, n_b))


class TestFinetune(unittest.TestCase):
    def test_sharpens_toward_the_accepted_answer(self):
        items = bootstrap.toy_items(1)
        table = bootstrap.toy_table(items)
        item = items[0]
        gold = str(item.gold)
        before = dict(table[item.prompt])
        bootstrap.finetune(table, [(item, gold)])
        row = table[item.prompt]
        self.assertGreater(row[gold], before[gold])
        self.assertGreater(sum(row.values()), sum(before.values()))
        self.assertEqual(min(row.values()), 1)

    def test_duplicates_in_a_round_are_counted_once(self):
        items = bootstrap.toy_items(1)
        item = items[0]
        gold = str(item.gold)
        once_table = bootstrap.toy_table(items)
        bootstrap.finetune(once_table, [(item, gold)])
        many_table = bootstrap.toy_table(items)
        bootstrap.finetune(many_table, [(item, gold)] * 5)
        self.assertEqual(many_table[item.prompt], once_table[item.prompt])

    def test_weights_stay_capped_and_positive(self):
        items = bootstrap.toy_items(1)
        table = bootstrap.toy_table(items)
        item = items[0]
        for _ in range(100):
            bootstrap.finetune(table, [(item, str(item.gold))])
        row = table[item.prompt]
        self.assertLessEqual(sum(row.values()), 10_000 + 4)
        self.assertGreaterEqual(min(row.values()), 1)


class TestRunBootstrap(unittest.TestCase):
    def make(self, seed=3, rounds=6, samples_per_prompt=4, **kwargs):
        items = bootstrap.toy_items(8, start=0)
        dev = bootstrap.toy_items(12, start=100)
        table = bootstrap.toy_table(list(items) + list(dev))
        return bootstrap.run_bootstrap(
            table, items, dev, bootstrap.exact_verifier, rounds=rounds,
            samples_per_prompt=samples_per_prompt, rng=random.Random(seed),
            **kwargs)

    def test_every_round_charges_the_matched_budget(self):
        history = self.make()
        self.assertEqual(len(history), 6)
        self.assertTrue(all(r.n_sampled == 4 * 8 for r in history))
        self.assertTrue(all(r.guard == 32 for r in history))

    def test_counts_add_up_every_round(self):
        for rec in self.make():
            self.assertEqual(rec.n_train + rec.n_dropped, rec.n_accepted)
            self.assertLessEqual(rec.n_train, rec.n_accepted)

    def test_dev_pass_rises_and_never_passes_one(self):
        history = self.make()
        self.assertLess(history[0].dev_pass, history[-1].dev_pass)
        self.assertTrue(all(0.0 < r.dev_pass < 1.0 for r in history))

    def test_duplicate_heavy_round_has_fewer_train_than_accepted(self):
        rec = self.make(rounds=1, samples_per_prompt=12)[0]
        self.assertLess(rec.n_train, rec.n_accepted)
        self.assertGreater(rec.n_dropped, 0)

    def test_guard_mismatch_raises(self):
        with self.assertRaises(ValueError):
            self.make(rounds=1, guard=1)

    def test_guard_equal_to_the_budget_passes(self):
        self.assertEqual(len(self.make(rounds=1, guard=32)), 1)

    def test_no_items_raises(self):
        with self.assertRaises(ValueError):
            bootstrap.run_bootstrap({}, [], [], bootstrap.exact_verifier, 1, 4,
                                    random.Random(0))

    def test_same_seed_gives_the_same_history(self):
        self.assertEqual(self.make(), self.make())

    def test_different_seed_changes_the_history(self):
        self.assertNotEqual(self.make(seed=3), self.make(seed=4))

    def test_round_record_is_frozen(self):
        rec = self.make(rounds=1)[0]
        with self.assertRaises(Exception):
            rec.dev_pass = 1.0


if __name__ == "__main__":
    unittest.main()
