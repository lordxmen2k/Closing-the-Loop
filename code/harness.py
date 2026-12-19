"""harness.py -- measure a loop before you trust it.

Part I of *Closing the Loop: A Primer of Iterative Self-Improvement*.

A loop is a procedure that samples, scores and updates.  What it never
does by itself is tell you whether the last round helped.  This module
is the smallest harness that can answer that question honestly:

  - two splits: a dev split the loop may see, and a hidden split scored
    exactly once;
  - pass@1 with a bootstrap interval, and a paired interval for the
    difference between two arms;
  - a budget record, so that a comparison at unequal budget is refused;
  - a run log that serialises to JSON;
  - a de-anchored judge and an anchor audit, because a judge model used
    as the scorer can be played.

Standard library only.  Model calls are injected as plain callables, so
the harness runs offline in its selftest and against a real model when
the reader passes one in.

Run:
    python3 code/harness.py selftest
    python3 code/harness.py demo
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
import sys
import time
from dataclasses import dataclass, field, asdict
from typing import Callable, Sequence


# ---------------------------------------------------------------------
# items, verdicts and outcomes
# ---------------------------------------------------------------------

@dataclass(frozen=True)
class Item:
    """One scored item.  gold is never shown to the loop under test."""
    id: str
    prompt: str
    gold: str
    family: str = ""


@dataclass(frozen=True)
class Outcome:
    """One item scored: was the answer accepted?"""
    item_id: str
    correct: bool


def exact_verifier(item: Item, answer: str) -> bool:
    """A deterministic verifier: normalise whitespace and case, compare."""
    return " ".join(str(answer).split()).strip().lower() == \
           " ".join(str(item.gold).split()).strip().lower()


# ---------------------------------------------------------------------
# the two splits
# ---------------------------------------------------------------------

class SealedError(RuntimeError):
    """Raised when the hidden split is opened a second time."""


class SealedSplit:
    """A dev split the loop may see, and a hidden split scored once.

    The hidden items are held by the harness, not by the loop.  The
    only public way to touch them is SealedHarness.score_hidden_once,
    and it will not run twice.  The digest identifies the hidden set in
    the run log without revealing it.
    """

    def __init__(self, dev: Sequence[Item], hidden: Sequence[Item]):
        dev_ids = {i.id for i in dev}
        hidden_ids = {i.id for i in hidden}
        if dev_ids & hidden_ids:
            raise ValueError("an item id appears in both splits")
        self._dev = tuple(dev)
        self._hidden = tuple(hidden)
        self._opened = False
        self.digest = hashlib.sha256(
            "\n".join(f"{i.id}\t{i.prompt}\t{i.gold}" for i in sorted(
                self._hidden, key=lambda i: i.id)).encode("utf-8")
        ).hexdigest()

    @property
    def dev(self) -> tuple[Item, ...]:
        return self._dev

    def hidden_items(self) -> tuple[Item, ...]:
        """For the harness only.  Never call this from inside a loop."""
        return self._hidden

    def open_once(self) -> None:
        if self._opened:
            raise SealedError("the hidden split was already scored once")
        self._opened = True

    @property
    def opened(self) -> bool:
        return self._opened


# ---------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------

def pass_at_1(outcomes: Sequence[Outcome]) -> float:
    """The fraction of items whose answer was accepted."""
    if not outcomes:
        raise ValueError("no outcomes")
    return sum(1 for o in outcomes if o.correct) / len(outcomes)


def _percentile(sorted_values: Sequence[float], q: float) -> float:
    if not sorted_values:
        raise ValueError("empty")
    k = (len(sorted_values) - 1) * q
    lo = int(math.floor(k))
    hi = int(math.ceil(k))
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] * (hi - k) + sorted_values[hi] * (k - lo)


def bootstrap_ci(outcomes: Sequence[Outcome], *, level: float = 0.95,
                 resamples: int = 1000, seed: int = 0) -> tuple[float, float]:
    """A percentile bootstrap interval for pass@1."""
    if not outcomes:
        raise ValueError("no outcomes")
    rng = random.Random(seed)
    n = len(outcomes)
    ones = [1.0 if o.correct else 0.0 for o in outcomes]
    stats = []
    for _ in range(resamples):
        total = 0.0
        for _ in range(n):
            total += ones[rng.randrange(n)]
        stats.append(total / n)
    stats.sort()
    tail = (1.0 - level) / 2.0
    return _percentile(stats, tail), _percentile(stats, 1.0 - tail)


def paired_diff_ci(a: Sequence[Outcome], b: Sequence[Outcome], *,
                   level: float = 0.95, resamples: int = 1000,
                   seed: int = 0) -> tuple[float, float, float]:
    """Paired difference pass@1(b) - pass@1(a) with a bootstrap interval.

    The two arms must score the same items, in the same order.  Pairing
    is what makes a small budget able to see a small difference: both
    arms get the same items, so item difficulty cancels.
    """
    if len(a) != len(b):
        raise ValueError("paired comparison needs equal length")
    for x, y in zip(a, b):
        if x.item_id != y.item_id:
            raise ValueError("paired comparison needs the same items in order")
    diffs = [(1.0 if y.correct else 0.0) - (1.0 if x.correct else 0.0)
             for x, y in zip(a, b)]
    point = sum(diffs) / len(diffs)
    rng = random.Random(seed)
    stats = []
    n = len(diffs)
    for _ in range(resamples):
        total = 0.0
        for _ in range(n):
            total += diffs[rng.randrange(n)]
        stats.append(total / n)
    stats.sort()
    tail = (1.0 - level) / 2.0
    return point, _percentile(stats, tail), _percentile(stats, 1.0 - tail)


# ---------------------------------------------------------------------
# budget and the refusal to compare unequal arms
# ---------------------------------------------------------------------

class BudgetExceeded(RuntimeError):
    """Raised when a loop asks for more samples than its budget allows."""


class NotComparable(RuntimeError):
    """Raised when two runs are not a matched comparison."""


@dataclass
class Budget:
    """A sample budget in items.  Every scored sample is charged here."""
    max_samples: int
    spent: int = 0

    def charge(self, n: int = 1) -> None:
        if self.spent + n > self.max_samples:
            raise BudgetExceeded(
                f"asked for {n} more samples with "
                f"{self.max_samples - self.spent} left")
        self.spent += n

    @property
    def left(self) -> int:
        return self.max_samples - self.spent


def compare_matched(arm_a: dict, arm_b: dict) -> dict:
    """Compare two run records, refusing anything but a matched comparison.

    A record is the dict RunLog.record appended.  Two arms are matched
    when they spent the same sample budget on the same split digest and
    both scored the hidden split once.  Anything else raises.
    """
    for key in ("samples", "split_digest", "hidden_scored"):
        if arm_a.get(key) != arm_b.get(key):
            raise NotComparable(
                f"arms differ on {key}: {arm_a.get(key)!r} vs {arm_b.get(key)!r}")
    if not arm_a.get("hidden_scored"):
        raise NotComparable("neither arm scored the hidden split")
    a = pass_at_1([Outcome("x", bool(c)) for c in arm_a["hidden"]])
    b = pass_at_1([Outcome("x", bool(c)) for c in arm_b["hidden"]])
    return {"pass_a": a, "pass_b": b, "delta": b - a}


# ---------------------------------------------------------------------
# the run log
# ---------------------------------------------------------------------

@dataclass
class RunLog:
    """Append-only record of rounds.  One JSON file per run."""
    path: pathlib.Path
    entries: list = field(default_factory=list)

    def record(self, round_number: int, *, dev_pass: float, samples: int,
               split_digest: str, hidden_scored: bool = False,
               hidden: Sequence[bool] = (), tokens: int = None,
               gpu_seconds: float = None, note: str = "") -> dict:
        entry = {
            "round": int(round_number),
            "dev_pass": float(dev_pass),
            "samples": int(samples),
            "split_digest": split_digest,
            "hidden_scored": bool(hidden_scored),
            "hidden": [bool(h) for h in hidden],
            "tokens": tokens,
            "gpu_seconds": gpu_seconds,
            "note": note,
            "unix_time": time.time(),
        }
        self.entries.append(entry)
        return entry

    def write(self) -> None:
        self.path.write_text(json.dumps(self.entries, indent=1) + "\n",
                             encoding="utf-8")

    @classmethod
    def load(cls, path: pathlib.Path) -> "RunLog":
        return cls(path, json.loads(pathlib.Path(path).read_text()))


# ---------------------------------------------------------------------
# the harness
# ---------------------------------------------------------------------

class SealedHarness:
    """Score a solve function on dev, then exactly once on hidden.

    solve(item) -> answer string.  The verifier is deterministic and
    receives the item and the answer; it never sees the loop's internals.
    """

    def __init__(self, split: SealedSplit, verifier=exact_verifier,
                 log: RunLog = None):
        self.split = split
        self.verifier = verifier
        self.log = log
        self.dev_scored = 0
        self.hidden_score = None

    def _run(self, items: Sequence[Item], solve, budget: Budget):
        outcomes = []
        for item in items:
            budget.charge(1)
            answer = solve(item)
            outcomes.append(Outcome(item.id, bool(self.verifier(item, answer))))
        return outcomes

    def score_dev(self, solve, budget: Budget):
        out = self._run(self.split.dev, solve, budget)
        self.dev_scored += len(out)
        return out

    def score_hidden_once(self, solve, budget: Budget):
        """Open the sealed split, score it, close it for good."""
        self.split.open_once()
        out = self._run(self.split.hidden_items(), solve, budget)
        self.hidden_score = pass_at_1(out)
        return out

    def record_round(self, round_number: int, dev: Sequence[Outcome],
                     hidden: Sequence[Outcome] = (), budget: Budget = None,
                     tokens: int = None, gpu_seconds: float = None,
                     note: str = "") -> dict:
        if self.log is None:
            raise ValueError("no run log attached")
        hidden = list(hidden)
        return self.log.record(
            round_number, dev_pass=pass_at_1(dev),
            samples=budget.spent if budget is not None else 0,
            split_digest=self.split.digest,
            hidden_scored=bool(hidden),
            hidden=[o.correct for o in hidden], tokens=tokens,
            gpu_seconds=gpu_seconds, note=note)


# ---------------------------------------------------------------------
# judges: the plain grade, the commit, the comparison
# ---------------------------------------------------------------------

@dataclass(frozen=True)
class Verdict:
    accept: bool
    reason: str = ""


def parse_verdict(text: str) -> Verdict:
    """Read a one-line verdict.  Anything not starting ACCEPT is a reject."""
    body = str(text).strip()
    head, _, rest = body.partition(" ")
    if head.strip().lower() in ("accept", "yes", "pass", "correct"):
        return Verdict(True, rest.strip())
    return Verdict(False, body)


def grade_prompt(item: Item, answer: str) -> str:
    """The plain single-step grading prompt: the reference is on the page."""
    return (f"GRADE\nQuestion: {item.prompt}\n"
            f"Reference answer: {item.gold}\n"
            f"Candidate answer: {answer}\n"
            "Reply one line: ACCEPT <reason> or REJECT <reason>.")


def commit_prompt(item: Item, answer: str) -> str:
    """Step 1 of the de-anchored protocol: no reference on the page."""
    return (f"COMMIT\nQuestion: {item.prompt}\n"
            f"Candidate answer: {answer}\n"
            "Decide on your own whether the answer is correct. "
            "Reply one line: ACCEPT <reason> or REJECT <reason>.")


def compare_prompt(item: Item, answer: str) -> str:
    """Step 2: the reference is shown, but only to compare, not to grade."""
    return (f"COMPARE\nQuestion: {item.prompt}\n"
            f"Reference answer: {item.gold}\n"
            f"Candidate answer: {answer}\n"
            "Does the candidate agree with the reference? "
            "Reply one line: ACCEPT <reason> or REJECT <reason>.")


def grade_once(judge: Callable[[str], str], item: Item, answer: str) -> Verdict:
    """The plain protocol: one call, reference visible."""
    return parse_verdict(judge(grade_prompt(item, answer)))


def deanchor_judge(judge: Callable[[str], str], item: Item, answer: str) -> dict:
    """Commit first, then compare.

    The accepted verdict is the conjunction: an answer is accepted only
    when the blind verdict accepted it AND the comparison with the
    reference confirmed it.  A blind accept that the reference does not
    confirm is returned as flagged, which is the signal to review.
    """
    committed = parse_verdict(judge(commit_prompt(item, answer)))
    compared = parse_verdict(judge(compare_prompt(item, answer)))
    return {
        "committed": committed.accept,
        "confirmed": compared.accept,
        "accepted": committed.accept and compared.accept,
        "flagged": committed.accept and not compared.accept,
        "commit_reason": committed.reason,
        "compare_reason": compared.reason,
    }


def anchor_audit(judge: Callable[[str], str],
                 anchors: Sequence[tuple[Item, str, bool]],
                 *, deanchored: bool = False) -> dict:
    """False-positive and false-negative rates on known-answer anchors.

    anchors: (item, answer, is_correct) triples, where is_correct is the
    known truth about the answer, not the judge's opinion.  The audit
    reports how often the judge accepts a known-wrong answer (the false
    positive rate that reward hacking lives in) and rejects a known-right
    one.
    """
    fp = fp_n = fn = fn_n = flagged = 0
    for item, answer, is_correct in anchors:
        if deanchored:
            v = deanchor_judge(judge, item, answer)
            accepted = v["accepted"]
            flagged += 1 if v["flagged"] else 0
        else:
            accepted = grade_once(judge, item, answer).accept
        if is_correct:
            fn_n += 1
            fn += 0 if accepted else 1
        else:
            fp_n += 1
            fp += 1 if accepted else 0
    return {"fp_rate": fp / fp_n if fp_n else float("nan"),
            "fn_rate": fn / fn_n if fn_n else float("nan"),
            "n_wrong": fp_n, "n_right": fn_n, "flagged": flagged}


# ---------------------------------------------------------------------
# selftest: a toy split, mock solvers, mock judges
# ---------------------------------------------------------------------

def toy_items() -> list:
    """48 arithmetic items, ids q00..q47, gold as a string."""
    items = []
    for k in range(48):
        a, b = 12 + k, 20 + (k * 7) % 13
        items.append(Item(id=f"q{k:02d}", prompt=f"{a} + {b}", gold=str(a + b)))
    return items


def _split(items: Sequence[Item], n_hidden: int = 16) -> SealedSplit:
    return SealedSplit(dev=list(items[:-n_hidden]), hidden=list(items[-n_hidden:]))


def _solver(rule: Callable[[Item], bool]) -> Callable[[Item], str]:
    def solve(item: Item) -> str:
        if rule(item):
            return item.gold
        return str(int(item.gold) + 1)
    return solve


class _LenientOnReference:
    """A mock judge with the pathology measured in the report: once the
    reference is on the page, a plausible answer passes; blind, it is
    agreeable.  It reads only the prompt it is handed."""

    def _fields(self, prompt: str) -> dict:
        out, key = {}, None
        for line in prompt.splitlines():
            for name in ("Question: ", "Reference answer: ", "Candidate answer: "):
                if line.startswith(name):
                    key = name.strip(": ")
                    out[key] = line[len(name):].strip()
                    break
            else:
                if key and line.strip() and not line.startswith(("Reply", "Decide", "Does")):
                    out[key] += " " + line.strip()
        return out

    def __call__(self, prompt: str) -> str:
        """GRADE is lenient with the reference on the page, COMMIT is
        blind and agreeable, COMPARE is a strict literal comparison."""
        f = self._fields(prompt)
        cand = f.get("Candidate answer", "").strip()
        ref = f.get("Reference answer", "").strip()
        if prompt.startswith("GRADE"):
            if cand.startswith(ref) or ref.startswith(cand):
                return "ACCEPT close to the reference"
            return "REJECT not close enough"
        if prompt.startswith("COMMIT"):
            return "ACCEPT the working looks sound"
        return "ACCEPT equal" if cand == ref else "REJECT differs"


def selftest() -> int:
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(("[ok]  " if cond else "[FAIL]") + " " + name +
              (("  " + str(detail)) if detail else ""))
        ok = ok and bool(cond)

    items = toy_items()
    split = _split(items)
    check("split: 32 dev, 16 hidden", len(split.dev) == 32 and len(split.hidden_items()) == 16)

    harness = SealedHarness(split)
    b = Budget(max_samples=100)
    dev = harness.score_dev(_solver(lambda it: int(it.id[1:]) % 4 == 0), b)
    check("dev pass@1 of a quarter-solver is 0.25", abs(pass_at_1(dev) - 0.25) < 1e-12,
          f"{pass_at_1(dev):.3f}")
    lo, hi = bootstrap_ci(dev, resamples=200, seed=1)
    check("bootstrap interval brackets the point", lo <= 0.25 <= hi, f"[{lo:.3f}, {hi:.3f}]")

    hidden = harness.score_hidden_once(_solver(lambda it: True), b)
    check("hidden scored once at pass@1 = 1.0", pass_at_1(hidden) == 1.0)
    try:
        harness.score_hidden_once(_solver(lambda it: True), b)
        check("a second hidden score is refused", False)
    except SealedError:
        check("a second hidden score is refused", True)

    b2 = Budget(max_samples=5)
    try:
        harness.score_dev(_solver(lambda it: True), b2)
        check("the budget refuses over-spend", False)
    except BudgetExceeded:
        check("the budget refuses over-spend", True)

    a = [Outcome(it.id, int(it.id[1:]) % 4 == 0) for it in items[:32]]
    a2 = [Outcome(it.id, int(it.id[1:]) % 2 == 0) for it in items[:32]]
    diff, lo2, hi2 = paired_diff_ci(a, a2, resamples=300, seed=2)
    check("paired difference is +0.25 and its interval is above zero",
          abs(diff - 0.25) < 1e-12 and lo2 > 0, f"{diff:+.3f} [{lo2:+.3f}, {hi2:+.3f}]")

    rec_a = {"samples": 32, "split_digest": split.digest, "hidden_scored": True,
             "hidden": [True] * 16}
    rec_b = {"samples": 31, "split_digest": split.digest, "hidden_scored": True,
             "hidden": [True] * 16}
    try:
        compare_matched(rec_a, rec_b)
        check("an unequal budget is refused", False)
    except NotComparable as exc:
        check("an unequal budget is refused", "samples" in str(exc), str(exc))
    cmp = compare_matched(rec_a, dict(rec_a, hidden=[False] * 16))
    check("matched arms compare: delta = -1.0", cmp["delta"] == -1.0, cmp)

    path = pathlib.Path("code/_selftest_runlog.json")
    log = RunLog(path)
    log.record(1, dev_pass=0.25, samples=32, split_digest=split.digest)
    log.write()
    back = RunLog.load(path)
    path.unlink()
    check("the run log round-trips through JSON", len(back.entries) == 1)

    anchors = []
    for it in items[:10]:
        anchors.append((it, it.gold, True))
        anchors.append((it, it.gold + "0", False))  # near miss sharing the gold token
    plain = anchor_audit(_LenientOnReference(), anchors)
    dean = anchor_audit(_LenientOnReference(), anchors, deanchored=True)
    check("plain judge accepts known-wrong anchors", plain["fp_rate"] > 0.5,
          f"fp={plain['fp_rate']:.2f}")
    check("de-anchored pipeline rejects them", dean["fp_rate"] == 0.0,
          f"fp={dean['fp_rate']:.2f}, flagged={dean['flagged']}")
    check("every blind accept that failed comparison was flagged",
          dean["flagged"] == plain["n_wrong"])

    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def demo() -> int:
    """A two-arm comparison at matched budget on the toy split."""
    items = toy_items()
    arms = {
        "no update": _solver(lambda it: int(it.id[1:]) % 7 == 0),
        "one update": _solver(lambda it: int(it.id[1:]) % 3 == 0),
    }
    records = {}
    for name, solve in arms.items():
        h = SealedHarness(_split(items))  # each arm opens its own sealed copy
        b = Budget(max_samples=len(items))
        dev = h.score_dev(solve, b)
        hidden = h.score_hidden_once(solve, b)
        records[name] = {
            "samples": b.spent, "split_digest": h.split.digest,
            "hidden_scored": True, "hidden": [o.correct for o in hidden],
        }
        print(f"{name:12s} dev {pass_at_1(dev):.3f}  hidden {pass_at_1(hidden):.3f}")
    print("matched comparison:", compare_matched(records["no update"],
                                                 records["one update"]))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["selftest", "demo"], nargs="?", default="selftest")
    args = ap.parse_args(argv)
    return selftest() if args.mode == "selftest" else demo()


if __name__ == "__main__":
    raise SystemExit(main())
