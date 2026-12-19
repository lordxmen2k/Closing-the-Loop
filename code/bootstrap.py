"""bootstrap.py -- filter, then fine-tune: sample, verify, dedupe, repeat.

Part II of *Closing the Loop: A Primer of Iterative Self-Improvement*.

The loop here is the smallest one that can manufacture its own training
set: a policy answers, a verifier keeps only the answers that pass, and
the kept answers are deduped before they sharpen the policy.  Nothing is
learned from an unverified sample, and every round charges the same
matched sample budget so that the rounds can be compared.

  - normalise and dedupe candidates before they become training data;
  - sample a round from a seeded toy policy table and keep verified answers;
  - sharpen the table toward accepted answers, each distinct answer once;
  - record each round with a matched-budget guard and dev pass@1.

Standard library only.  The policy and the verifier are plain callables
injected into the loop, so the selftest runs offline against a toy table.

Run:
    python3 code/bootstrap.py selftest
    python3 code/bootstrap.py demo
"""

from __future__ import annotations

import argparse
import random
from dataclasses import dataclass
from typing import Callable, Sequence


# ---------------------------------------------------------------------
# the toy task, the policy and the verifier
# ---------------------------------------------------------------------

@dataclass(frozen=True)
class Item:
    """One toy item.  The answer is a string; gold is never shown."""
    id: str
    prompt: int
    gold: int


Verifier = Callable[[Item, str], bool]


def normalise(text: str) -> str:
    """Collapse whitespace, lowercase and strip."""
    return " ".join(str(text).split()).strip().lower()


def exact_verifier(item: Item, candidate: str) -> bool:
    """A deterministic verifier: the normalised answer equals the gold."""
    return normalise(candidate) == str(item.gold)


def toy_items(n: int = 8, start: int = 0, n_prompts: int = 8) -> list[Item]:
    """n items over n_prompts questions: prompt is the question, gold is 3p + 1."""
    return [Item(id=f"q{start + k:02d}", prompt=(start + k) % n_prompts,
                 gold=3 * ((start + k) % n_prompts) + 1) for k in range(n)]


def toy_table(items: Sequence[Item]) -> dict[int, dict[str, int]]:
    """A flat prior over four candidate answers per prompt, one of them gold."""
    table: dict[int, dict[str, int]] = {}
    for item in items:
        gold = item.gold
        table[item.prompt] = {str(gold): 1, str(gold + 1): 1,
                              str(gold - 1): 1, str(gold + 2): 1}
    return table


def table_policy(table: dict[int, dict[str, int]], rng: random.Random,
                 explore: float = 0.25) -> Callable[[Item], str]:
    """A seeded re-roll over the table: weighted, sometimes uniform.

    With probability explore the policy ignores the weights and picks a
    candidate uniformly.  Every candidate answer keeps a floor of
    probability, so dev pass@1 can approach 1.0 but never reach it.
    """
    def policy(item: Item) -> str:
        row = table[item.prompt]
        answers = list(row)
        if rng.random() < explore:
            return answers[rng.randrange(len(answers))]
        return rng.choices(answers, weights=[row[a] for a in answers], k=1)[0]
    return policy


# ---------------------------------------------------------------------
# dedupe and sampling: the two listing slices of chapter 7
# ---------------------------------------------------------------------

# ---------------------------------------------------------------------
# dedupe  --  keep the first occurrence of each normalised candidate
# ---------------------------------------------------------------------
def dedupe(candidates: Sequence[str]) -> tuple[list[str], int]:
    """Keep the first occurrence of each normalised candidate."""
    kept: list[str] = []
    seen: set[str] = set()
    total = 0
    for candidate in candidates:
        total += 1
        key = normalise(candidate)
        if key in seen:
            continue
        seen.add(key)
        kept.append(key)
    return kept, total - len(kept)


# ---------------------------------------------------------------------
# sample_round  --  draw a round and keep only the verified candidates
# ---------------------------------------------------------------------
def sample_round(policy: Callable[[Item], str], items: Sequence[Item],
                 verifier: Verifier, samples_per_prompt: int,
                 rng: random.Random) -> tuple[list[tuple[Item, str]], int]:
    """Draw samples_per_prompt answers per item; keep the verified ones."""
    order = list(items)
    rng.shuffle(order)
    accepted: list[tuple[Item, str]] = []
    n_sampled = 0
    for item in order:
        for _ in range(samples_per_prompt):
            candidate = policy(item)
            n_sampled += 1
            if verifier(item, candidate):
                accepted.append((item, candidate))
    return accepted, n_sampled


def _cap_row(row: dict[str, int], cap: int = 10_000) -> None:
    """Rescale a weight row so its total stays inside the sampler's range."""
    total = sum(row.values())
    if total > cap:
        for key, weight in row.items():
            row[key] = max(1, weight * cap // total)


def finetune(table: dict[int, dict[str, int]],
             accepted: Sequence[tuple[Item, str]],
             lr: float = 0.5) -> None:
    """Sharpen the table toward the accepted answers, in place.

    Each distinct (prompt, normalised answer) pair counts once, so a
    duplicate-heavy round cannot outvote a varied one.  The accepted
    answer gains a slice of the row's mass; _cap_row keeps the integers
    small enough for the weighted sampler.
    """
    seen: set[tuple[int, str]] = set()
    for item, answer in accepted:
        key = (item.prompt, normalise(answer))
        if key in seen:
            continue
        seen.add(key)
        row = table.setdefault(item.prompt, {key[1]: 1})
        total = max(1, sum(row.values()))
        row[key[1]] = row.get(key[1], 0) + max(1, int(round(lr * total)))
        _cap_row(row)


def dev_pass_at_1(policy: Callable[[Item], str], items: Sequence[Item],
                  verifier: Verifier, draws: int = 4) -> float:
    """Dev pass@1: one answer per item per draw, averaged over draws."""
    hits = 0
    total = 0
    for _ in range(draws):
        for item in items:
            total += 1
            if verifier(item, policy(item)):
                hits += 1
    return hits / total


@dataclass(frozen=True)
class RoundRecord:
    """One round of sample, verify, dedupe, fine-tune and dev scoring.

    guard is the per-round sample budget that the matched-budget guard
    enforced for this round.
    """
    round: int
    n_sampled: int
    n_accepted: int
    n_train: int
    n_dropped: int
    dev_pass: float
    guard: int


def run_bootstrap(table: dict[int, dict[str, int]], items: Sequence[Item],
                  dev_items: Sequence[Item], verifier: Verifier, rounds: int,
                  samples_per_prompt: int, rng: random.Random, guard: int = 0,
                  lr: float = 0.5, dev_draws: int = 4) -> list[RoundRecord]:
    """Run the loop for a fixed number of rounds and return its history.

    Each round samples, verifies, dedupes the accepted answers (the training
    set is the deduped set), fine-tunes the table, then measures dev pass@1.
    guard is the matched-budget guard: samples_per_prompt * len(items) is
    the expected charge, or the caller's declared budget when guard is set,
    and any other charge raises ValueError.
    """
    if not items:
        raise ValueError("no items to sample")
    policy = table_policy(table, rng)
    expected = samples_per_prompt * len(items)
    history: list[RoundRecord] = []
    for round_number in range(1, rounds + 1):
        accepted, n_sampled = sample_round(policy, items, verifier,
                                           samples_per_prompt, rng)
        if n_sampled != expected or (guard and n_sampled != guard):
            raise ValueError(f"matched-budget guard: round {round_number} charged "
                             f"{n_sampled} samples, expected {expected}, guard {guard}")
        train, n_dropped = dedupe([answer for _, answer in accepted])
        finetune(table, accepted, lr=lr)
        dev = dev_pass_at_1(policy, dev_items, verifier, draws=dev_draws)
        history.append(RoundRecord(round=round_number, n_sampled=n_sampled,
                                   n_accepted=len(accepted), n_train=len(train),
                                   n_dropped=n_dropped, dev_pass=dev,
                                   guard=guard or expected))
    return history


# ---------------------------------------------------------------------
# selftest and demo
# ---------------------------------------------------------------------

def selftest() -> int:
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(("[ok]  " if cond else "[FAIL]") + " " + name +
              (("  " + str(detail)) if detail else ""))
        ok = ok and bool(cond)

    base = ["7", "8", "9", "10"]
    kept, dropped = dedupe(base + [f"  {c.upper()} " for c in base])
    check("dedupe removes the planted duplicate block with the right count",
          kept == base and dropped == 4, f"kept={kept} dropped={dropped}")

    items = toy_items(8, start=0)
    dev = toy_items(12, start=100)
    history = run_bootstrap(toy_table(list(items) + list(dev)), items, dev,
                            exact_verifier, rounds=6, samples_per_prompt=4,
                            rng=random.Random(3))
    check("n_sampled equals samples_per_prompt * len(items) every round",
          all(r.n_sampled == 4 * len(items) for r in history),
          f"{history[0].n_sampled} per round")
    check("n_train + n_dropped equals n_accepted every round",
          all(r.n_train + r.n_dropped == r.n_accepted for r in history))
    check("dev pass@1 rises from the first round to the last",
          history[0].dev_pass < history[-1].dev_pass,
          f"{history[0].dev_pass:.3f} -> {history[-1].dev_pass:.3f}")
    check("dev pass@1 never passes 1.0",
          all(0.0 < r.dev_pass < 1.0 for r in history))

    heavy = run_bootstrap(toy_table(list(items) + list(dev)), items, dev,
                          exact_verifier, rounds=1, samples_per_prompt=12,
                          rng=random.Random(4))
    check("duplicate-heavy sampling gives n_train < n_accepted",
          heavy[0].n_train < heavy[0].n_accepted,
          f"{heavy[0].n_train} train, {heavy[0].n_accepted} accepted")

    try:
        run_bootstrap(toy_table(list(items) + list(dev)), items, dev,
                      exact_verifier, rounds=1, samples_per_prompt=4,
                      rng=random.Random(3), guard=1)
        check("a guard mismatch raises ValueError", False)
    except ValueError as exc:
        check("a guard mismatch raises ValueError", "guard" in str(exc), str(exc))

    again = run_bootstrap(toy_table(list(items) + list(dev)), items, dev,
                          exact_verifier, rounds=6, samples_per_prompt=4,
                          rng=random.Random(3))
    check("the same seed gives the same history", again == history)

    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def demo() -> int:
    """Six rounds of sample, verify, dedupe and fine-tune on the toy task."""
    items = toy_items(8, start=0)
    dev = toy_items(12, start=100)
    table = toy_table(list(items) + list(dev))
    history = run_bootstrap(table, items, dev, exact_verifier, rounds=6,
                            samples_per_prompt=4, rng=random.Random(3))
    print(f"{'round':>5} {'sampled':>8} {'accepted':>9} {'train':>6} {'dev pass':>9}")
    for rec in history:
        print(f"{rec.round:5d} {rec.n_sampled:8d} {rec.n_accepted:9d} "
              f"{rec.n_train:6d} {rec.dev_pass:9.3f}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["selftest", "demo"], nargs="?", default="selftest")
    args = ap.parse_args(argv)
    return selftest() if args.mode == "selftest" else demo()


if __name__ == "__main__":
    raise SystemExit(main())
