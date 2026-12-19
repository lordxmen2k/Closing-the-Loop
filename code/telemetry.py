"""telemetry.py -- what the loop spent, and what variety it bought.

Part IV of *Closing the Loop: A Primer of Iterative Self-Improvement*.

A budget counted only at the end cannot stop a run that is already
over.  This module measures the two things a loop is tempted to hide:
how duplicated its samples are, and how much the judging costs on top
of the training it judges.

  - diversity: unique ratio, mean pairwise Jaccard distance, token entropy;
  - duplicate_rate: how much of a corpus has a near neighbour;
  - BudgetLedger: charge spends against a cap, keep the evaluation
    charge separate, and refuse a charge that would go over.

Standard library only.  The samples are plain strings and the charges
are plain numbers, so the selftest runs offline.

Run:
    python3 code/telemetry.py selftest
    python3 code/telemetry.py demo
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
from dataclasses import asdict, dataclass
from typing import Sequence


_WORD = re.compile(r"[a-z0-9']+")


def normalise(text: str) -> str:
    """Collapse whitespace, lowercase and strip."""
    return " ".join(str(text).lower().split()).strip()


def tokens(text: str) -> list[str]:
    """Lowercased word tokens with punctuation dropped."""
    return _WORD.findall(str(text).lower())


def _token_sets(samples: Sequence[str]) -> list[set[str]]:
    return [set(tokens(sample)) for sample in samples]


def jaccard_similarity(a: set[str], b: set[str]) -> float:
    """Token Jaccard similarity; two empty sets count as identical."""
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _pair_indices(n: int, max_pairs: int):
    """Deterministic pair indices: all pairs, or a seeded cap of them."""
    total = n * (n - 1) // 2
    if total <= max_pairs:
        for i in range(n):
            for j in range(i + 1, n):
                yield i, j
        return
    rng = random.Random(0)
    seen: set[tuple[int, int]] = set()
    while len(seen) < max_pairs:
        i, j = rng.randrange(n), rng.randrange(n)
        if i == j:
            continue
        if i > j:
            i, j = j, i
        if (i, j) in seen:
            continue
        seen.add((i, j))
        yield i, j


# ---------------------------------------------------------------------
# diversity  --  unique ratio, pairwise Jaccard distance, token entropy
# ---------------------------------------------------------------------

def diversity(samples: Sequence[str], max_pairs: int = 4000) -> dict:
    """Measure how varied a corpus is, capping the pairwise work.

    Returns n, unique_ratio over normalised samples, the mean pairwise
    Jaccard distance (all pairs when few enough, else a fixed seeded
    sample of max_pairs pairs), and the entropy in bits of the token
    distribution.
    """
    n = len(samples)
    if n == 0:
        return {"n": 0, "unique_ratio": 0.0,
                "mean_jaccard_distance": 0.0, "entropy_bits": 0.0}
    unique = len({normalise(s) for s in samples})
    sets = _token_sets(samples)
    distances = [1.0 - jaccard_similarity(sets[i], sets[j])
                 for i, j in _pair_indices(n, max_pairs)]
    mean_distance = sum(distances) / len(distances) if distances else 0.0
    counts: dict[str, int] = {}
    for sample in samples:
        for token in tokens(sample):
            counts[token] = counts.get(token, 0) + 1
    total = sum(counts.values())
    entropy = -sum((c / total) * math.log2(c / total)
                   for c in counts.values()) if total else 0.0
    return {"n": n, "unique_ratio": unique / n,
            "mean_jaccard_distance": mean_distance,
            "entropy_bits": entropy}


# ---------------------------------------------------------------------
# duplicate_rate  --  the fraction of samples with a near neighbour
# ---------------------------------------------------------------------

def duplicate_rate(samples: Sequence[str], threshold: float = 0.8) -> float:
    """Fraction of samples whose nearest neighbour reaches threshold."""
    n = len(samples)
    if n < 2:
        return 0.0
    sets = _token_sets(samples)
    flagged = 0
    for i, left in enumerate(sets):
        for j, right in enumerate(sets):
            if i != j and jaccard_similarity(left, right) >= threshold:
                flagged += 1
                break
    return flagged / n


class BudgetError(RuntimeError):
    """Raised when a charge would take the ledger past its cap."""


# ---------------------------------------------------------------------
# BudgetLedger  --  spend, evaluation spend, and the refusal
# ---------------------------------------------------------------------

@dataclass
class BudgetLedger:
    """What a run spent, with the evaluation charge kept separate."""
    samples: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    calls: int = 0
    gpu_seconds: float = 0.0
    eval_samples: int = 0
    eval_tokens_in: int = 0
    eval_tokens_out: int = 0
    eval_calls: int = 0
    eval_gpu_seconds: float = 0.0

    # -----------------------------------------------------------------
    # charge and refuse  --  spend now, or refuse and leave it unchanged
    # -----------------------------------------------------------------

    def charge(self, samples: int = 0, tokens_in: int = 0,
               tokens_out: int = 0, calls: int = 0,
               gpu_seconds: float = 0.0, *, cap: int | None = None,
               what: str = "charge") -> None:
        """Add a spend; with cap, refuse before changing anything."""
        if cap is not None and self.samples + samples > cap:
            raise BudgetError(
                f"{what}: {self.samples + samples} samples exceeds cap {cap}")
        self.samples += samples
        self.tokens_in += tokens_in
        self.tokens_out += tokens_out
        self.calls += calls
        self.gpu_seconds += gpu_seconds

    def refuse_if_over(self, cap: int, what: str = "budget") -> None:
        """Raise BudgetError when the ledger has spent past cap."""
        if self.samples > cap:
            raise BudgetError(
                f"{what}: spent {self.samples} samples of {cap}")

    # -----------------------------------------------------------------
    # evaluation charge, remaining, and serialisation
    # -----------------------------------------------------------------

    def evaluation_charge(self, samples: int = 0, tokens_in: int = 0,
                          tokens_out: int = 0, calls: int = 0,
                          gpu_seconds: float = 0.0, *,
                          cap: int | None = None,
                          what: str = "evaluation") -> None:
        """Charge the cost of judging separately from training."""
        self.charge(samples, tokens_in, tokens_out, calls, gpu_seconds,
                    cap=cap, what=what)
        self.eval_samples += samples
        self.eval_tokens_in += tokens_in
        self.eval_tokens_out += tokens_out
        self.eval_calls += calls
        self.eval_gpu_seconds += gpu_seconds

    def remaining(self, cap: int) -> int:
        """Samples left under cap; negative once the ledger is over."""
        return cap - self.samples

    def summary(self) -> dict:
        """Training spend, evaluation spend, and the total, all as dicts."""
        eval_spend = {"samples": self.eval_samples,
                      "tokens_in": self.eval_tokens_in,
                      "tokens_out": self.eval_tokens_out,
                      "calls": self.eval_calls,
                      "gpu_seconds": self.eval_gpu_seconds}
        total = {"samples": self.samples, "tokens_in": self.tokens_in,
                 "tokens_out": self.tokens_out, "calls": self.calls,
                 "gpu_seconds": self.gpu_seconds}
        train = {key: total[key] - eval_spend[key] for key in total}
        return {"train": train, "eval": eval_spend, "total": total}

    def to_json(self) -> str:
        """Serialise the ledger; the evaluation fields travel with it."""
        return json.dumps(asdict(self), sort_keys=True)

    @classmethod
    def from_json(cls, text: str) -> "BudgetLedger":
        """Read a ledger back from JSON."""
        return cls(**json.loads(text))


# ---------------------------------------------------------------------
# selftest: varied and duplicated corpora, a ledger over its cap
# ---------------------------------------------------------------------

def selftest() -> int:
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(("[ok]  " if cond else "[FAIL]") + " " + name +
              (("  " + str(detail)) if detail else ""))
        ok = ok and bool(cond)

    identical = ["the same answer"] * 4
    d_identical = diversity(identical)
    check("identical samples give unique_ratio 1/n",
          abs(d_identical["unique_ratio"] - 0.25) < 1e-12,
          f"{d_identical['unique_ratio']:.3f}")

    distinct = ["alpha beta", "gamma delta", "epsilon zeta", "eta theta"]
    d_distinct = diversity(distinct)
    check("distinct samples give unique_ratio 1.0",
          d_distinct["unique_ratio"] == 1.0,
          f"{d_distinct['unique_ratio']:.3f}")

    one_token = diversity(["solo"])
    check("a one-token corpus has 0 bits of entropy",
          abs(one_token["entropy_bits"]) < 1e-12,
          f"{one_token['entropy_bits']:.3f}")
    balanced = diversity(["alpha", "beta"])
    check("a balanced two-token corpus has 1 bit of entropy",
          abs(balanced["entropy_bits"] - 1.0) < 1e-12,
          f"{balanced['entropy_bits']:.3f}")

    duplicated = ["the same line again"] * 5
    varied = ["alpha beta gamma", "delta epsilon zeta", "eta theta iota",
              "kappa lambda mu", "nu xi omicron"]
    check("duplicate_rate separates a duplicated corpus from a varied one",
          duplicate_rate(duplicated) == 1.0 and duplicate_rate(varied) == 0.0,
          f"{duplicate_rate(duplicated):.2f} vs {duplicate_rate(varied):.2f}")

    ledger = BudgetLedger()
    ledger.charge(samples=6, tokens_in=100, tokens_out=40, calls=6,
                  gpu_seconds=1.5, cap=10)
    before = ledger.to_json()
    refused = False
    try:
        ledger.charge(samples=5, tokens_in=50, tokens_out=20, calls=5,
                      cap=10, what="training round")
    except BudgetError:
        refused = True
    check("a spend past the cap is refused and the ledger is unchanged",
          refused and ledger.to_json() == before,
          f"remaining {ledger.remaining(10)}")

    ledger.evaluation_charge(samples=2, tokens_in=30, tokens_out=5,
                             calls=2, gpu_seconds=0.5, cap=10)
    summary = ledger.summary()
    sums_match = all(abs(summary["train"][key] + summary["eval"][key]
                         - summary["total"][key]) < 1e-12
                     for key in summary["total"])
    check("the evaluation charge is reported separately and sums to total",
          sums_match and summary["eval"]["samples"] == 2
          and summary["train"]["samples"] == 6,
          f"train {summary['train']['samples']}, "
          f"eval {summary['eval']['samples']}, "
          f"total {summary['total']['samples']}")

    back = BudgetLedger.from_json(ledger.to_json())
    check("a JSON round-trip returns equal totals",
          back == ledger and back.summary() == summary)

    over = BudgetLedger()
    over.charge(samples=7)
    raised = False
    try:
        over.refuse_if_over(6, "demo")
    except BudgetError:
        raised = True
    check("refuse_if_over raises once the cap is passed", raised)

    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def demo() -> int:
    """A varied corpus, a duplicated corpus, and a ledger over its cap."""
    varied = [f"attempt {i}: step {i} names token {chr(97 + i)}"
              for i in range(6)]
    duplicated = ["the same answer again"] * 6
    for name, corpus in (("varied", varied), ("duplicated", duplicated)):
        d = diversity(corpus)
        print(f"{name:11s} n={d['n']} unique={d['unique_ratio']:.2f} "
              f"distance={d['mean_jaccard_distance']:.2f} "
              f"entropy={d['entropy_bits']:.2f} bits "
              f"duplicates={duplicate_rate(corpus):.2f}")
    ledger = BudgetLedger()
    ledger.charge(samples=8, tokens_in=120, tokens_out=40, calls=8,
                  gpu_seconds=1.5)
    ledger.evaluation_charge(samples=2, tokens_in=30, tokens_out=5, calls=2)
    print("ledger:", ledger.summary())
    try:
        ledger.charge(samples=5, cap=10, what="training round")
    except BudgetError as exc:
        print("refused:", exc)
    print("remaining at cap 10:", ledger.remaining(10))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["selftest", "demo"], nargs="?",
                    default="selftest")
    args = ap.parse_args(argv)
    return selftest() if args.mode == "selftest" else demo()


if __name__ == "__main__":
    raise SystemExit(main())
