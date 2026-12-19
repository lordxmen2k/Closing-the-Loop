"""selfplay.py -- grow a task from zero data, calibrated and novel.

Part II of *Closing the Loop: A Primer of Iterative Self-Improvement*.

A questioner can ask for any difficulty, and a responder that always
succeeds teaches nothing, as does one that always fails.  This module
keeps the task in the band where the responder is about half right and
keeps the question pool from collapsing onto a handful of repeats.

  - three roles: questioner, responder and verifier in a toy sum world;
  - calibration to the difficulty whose solve rate is nearest the target;
  - a token-Jaccard novelty filter over the pool of questions;
  - a loop that calibrates, filters, attempts and updates the skill table.

Standard library only.  The skill table is a plain dict of solve rates, so
the selftest runs offline without a model.

Run:
    python3 code/selfplay.py selftest
    python3 code/selfplay.py demo
"""

from __future__ import annotations

import argparse
import random
from dataclasses import dataclass
from typing import Sequence


# ---------------------------------------------------------------------
# the toy world
# ---------------------------------------------------------------------

@dataclass(frozen=True)
class Question:
    """A small sum: text is the prompt, gold the exact value."""
    text: str
    gold: str
    difficulty: int


# ---------------------------------------------------------------------
# selfplay-roles  --  questioner, responder and verifier
# ---------------------------------------------------------------------
def questioner(rng: random.Random, difficulty: int) -> Question:
    """Propose a difficulty and write a sum with that many terms."""
    terms = [rng.randint(1, 9) for _ in range(max(1, int(difficulty)))]
    return Question(text=" + ".join(str(t) for t in terms),
                    gold=str(sum(terms)), difficulty=len(terms))


def responder(question: Question, skill: dict[int, float],
              rng: random.Random) -> str:
    """Answer correctly with probability skill[difficulty], else a near miss."""
    if rng.random() < skill.get(question.difficulty, 0.0):
        return question.gold
    return str(int(question.gold) + rng.choice((-2, -1, 1, 2)))


def verifier(question: Question, answer: str) -> bool:
    """Compare the candidate answer with the exact value."""
    return " ".join(str(answer).split()) == " ".join(question.gold.split())


# ---------------------------------------------------------------------
# calibrate  --  aim at the difficulty nearest the target solve rate
# ---------------------------------------------------------------------
def calibrate(rates: dict[int, float], target: float = 0.5,
              band: float = 0.2) -> tuple[int, float, str]:
    """Choose the difficulty whose solve rate is nearest the target.

    Returns (difficulty, rate, status), where status is "kept" inside
    target +/- band, "too easy" above it and "too hard" below it.
    """
    if not rates:
        raise ValueError("no solve rates to calibrate against")
    difficulty, rate = min(rates.items(),
                           key=lambda kv: (abs(kv[1] - target), kv[0]))
    if rate > target + band:
        status = "too easy"
    elif rate < target - band:
        status = "too hard"
    else:
        status = "kept"
    return difficulty, rate, status


def _question_tokens(item: Question | str) -> set[str]:
    text = item.text if isinstance(item, Question) else str(item)
    return set(" ".join(text.lower().split()).split())


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


# ---------------------------------------------------------------------
# novelty_filter  --  keep questions unlike anything already seen
# ---------------------------------------------------------------------
def novelty_filter(questions: Sequence[Question],
                   seen: Sequence[Question | str],
                   threshold: float = 0.8) -> tuple[list[Question], int]:
    """Keep questions whose greatest token Jaccard to seen is below threshold.

    Returns (kept, n_rejected).  seen is not modified, and a batch is
    checked against seen only, so a caller filtering a batch against
    itself passes each question in turn.  Spacing and case are ignored.
    """
    seen_tokens = [_question_tokens(s) for s in seen]
    kept: list[Question] = []
    rejected = 0
    for question in questions:
        tokens = _question_tokens(question)
        closest = max((_jaccard(tokens, s) for s in seen_tokens), default=0.0)
        if closest < threshold:
            kept.append(question)
        else:
            rejected += 1
    return kept, rejected


def duplicate_fraction(questions: Sequence[Question],
                       threshold: float = 0.8) -> float:
    """The fraction of a pool that repeats an earlier question in it."""
    earlier: list[Question] = []
    repeats = 0
    for question in questions:
        kept, _ = novelty_filter([question], earlier, threshold)
        if kept:
            earlier.append(question)
        else:
            repeats += 1
    return repeats / len(questions) if questions else 0.0


# ---------------------------------------------------------------------
# the self-play loop
# ---------------------------------------------------------------------

DEFAULT_SKILL: dict[int, float] = {1: 0.95, 2: 0.75, 3: 0.55,
                                   4: 0.35, 5: 0.2, 6: 0.08}


def update_skill(skill: dict[int, float], difficulty: int, correct: bool,
                 lr: float = 0.1) -> float:
    """Move the solve rate toward success, with a smaller drop on failure."""
    rate = skill.get(difficulty, 0.5)
    rate += lr * (1.0 - rate) if correct else -lr * 0.25 * rate
    rate = min(0.98, max(0.02, rate))
    skill[difficulty] = rate
    return rate


def selfplay(rounds: int, rng: random.Random, novelty: bool = True,
             target: float = 0.5, *, questions_per_round: int = 8,
             threshold: float = 0.8, lr: float = 0.1,
             skill: dict[int, float] | None = None) -> list[dict]:
    """Calibrate, generate, filter, attempt and update; one record a round.

    If skill is given it is updated in place, so a caller can inspect the
    table after the loop.  A novelty-free run keeps every question, which
    lets the pool repeat itself.
    """
    if skill is None:
        skill = dict(DEFAULT_SKILL)
    pool: list[Question] = []
    records: list[dict] = []
    for number in range(1, rounds + 1):
        difficulty, _, status = calibrate(skill, target=target)
        generated = [questioner(rng, difficulty)
                     for _ in range(questions_per_round)]
        kept: list[Question] = []
        rejected = 0
        for question in generated:
            if novelty:
                fresh, missed = novelty_filter([question], pool, threshold)
                if fresh:
                    kept.append(question)
                    pool.append(question)
                rejected += missed
            else:
                kept.append(question)
                pool.append(question)
        correct = 0
        for question in kept:
            hit = verifier(question, responder(question, skill, rng))
            correct += int(hit)
            update_skill(skill, question.difficulty, hit, lr=lr)
        records.append({
            "round": number,
            "difficulty": (sum(q.difficulty for q in kept) / len(kept)
                           if kept else float(difficulty)),
            "solve_rate": correct / len(kept) if kept else 0.0,
            "rejection_rate": rejected / len(generated) if generated else 0.0,
            "pool_duplicate_rate": duplicate_fraction(pool, threshold),
            "calibration": status,
            "pool": len(pool),
        })
    return records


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

    rates = {1: 1.0, 2: 0.47, 3: 0.0}
    difficulty, rate, status = calibrate(rates)
    check("calibration aims between the extremes at 0.47, kept",
          difficulty == 2 and status == "kept" and 0.0 < rate < 1.0,
          f"d={difficulty} rate={rate} {status}")
    easy = calibrate({1: 0.9, 2: 0.0})
    check("a pool above the band is reported too easy",
          easy[0] == 1 and easy[2] == "too easy", f"{easy}")
    hard = calibrate({1: 0.0, 2: 0.05, 3: 1.0})
    check("a pool below the band is reported too hard",
          hard[0] == 2 and hard[2] == "too hard", f"{hard}")

    seen = [Question("3 + 5", "8", 2)]
    planted = Question("5 + 3", "8", 2)
    fresh = Question("2 + 4", "6", 2)
    kept, rejected = novelty_filter([planted, fresh], seen)
    check("a planted near-duplicate is rejected and a fresh question kept",
          kept == [fresh] and rejected == 1, f"kept={len(kept)} rejected={rejected}")

    skill = dict(DEFAULT_SKILL)
    first_difficulty = calibrate(skill)[0]
    before = skill[first_difficulty]
    records = selfplay(12, random.Random(5), novelty=True, skill=skill)
    check("the loop raises the solve rate on the calibrated band",
          skill[first_difficulty] > before,
          f"d={first_difficulty} {before:.2f} -> {skill[first_difficulty]:.2f}")
    check("every round has a difficulty, solve rate and rejection rate",
          len(records) == 12 and all(
              0.0 <= r["solve_rate"] <= 1.0 and 0.0 <= r["rejection_rate"] <= 1.0
              for r in records))
    check("the filtered pool carries no duplicates",
          records[-1]["pool_duplicate_rate"] == 0.0,
          f"dup={records[-1]['pool_duplicate_rate']:.3f}")

    plain = selfplay(10, random.Random(4), novelty=False)
    filtered = selfplay(10, random.Random(4), novelty=True)
    check("without filtering the pool saturates",
          plain[-1]["pool_duplicate_rate"] > filtered[-1]["pool_duplicate_rate"]
          and plain[-1]["rejection_rate"] == 0.0,
          f"plain={plain[-1]['pool_duplicate_rate']:.3f} "
          f"filtered={filtered[-1]['pool_duplicate_rate']:.3f}")
    check("with filtering the pool rejects repeats",
          filtered[-1]["rejection_rate"] > 0.0,
          f"rejected={filtered[-1]['rejection_rate']:.3f}")

    again = selfplay(12, random.Random(5), novelty=True)
    check("the same seed gives the same history", again == records)

    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def demo() -> int:
    """Ten rounds of self-play on the toy sum world."""
    records = selfplay(10, random.Random(7), novelty=True)
    print(f"{'round':>5}  {'difficulty':>10}  {'solve':>6}  {'rejected':>8}")
    for r in records:
        print(f"{r['round']:5d}  {r['difficulty']:10.2f}  "
              f"{r['solve_rate']:6.3f}  {r['rejection_rate']:8.3f}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["selftest", "demo"], nargs="?",
                    default="selftest")
    args = ap.parse_args(argv)
    return selftest() if args.mode == "selftest" else demo()


if __name__ == "__main__":
    raise SystemExit(main())
