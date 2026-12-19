"""revise.py -- revise the harness, not the weights.

Part III of *Closing the Loop: A Primer of Iterative Self-Improvement*.

When the model is frozen, the only thing the loop can still change is
the prompt it runs on.  A harness is a plain dict of prompt sections
plus a history of notes; a revision appends one note to one section,
and keep_best accepts it only when it beats the incumbent.

  - apply_revision appends a note to a section without mutating its input;
  - pairwise_prefer takes the higher score, then the lower cost, then the
    later entry in the iteration history;
  - keep_best scores each candidate on the same runs and never replaces
    the best with a worse revision;
  - a harness and its history round-trip through JSON.

Standard library only.  The scorer is injected as a plain callable, so
the selftest runs offline on a toy harness and toy runs.

Run:
    python3 code/revise.py selftest
    python3 code/revise.py demo
"""

from __future__ import annotations

import argparse
import copy
import json
import pathlib
from typing import Callable, Sequence

Candidate = tuple[dict, float, int]
Feedback = str | tuple[str, str]


# ---------------------------------------------------------------------
# harness shape: prompt sections plus a history of notes
# ---------------------------------------------------------------------

def toy_harness() -> dict:
    """A small harness with two prompt sections and an empty history."""
    return {
        "system": ["You are a careful assistant."],
        "steps": ["Read the question.", "Answer with one number."],
        "history": [],
    }


def apply_revision(harness: dict, note: str, section: str = "steps") -> dict:
    """Return a new harness with note appended to a section's lines.

    The input is never mutated: every section list and the history list
    are copied first.  The note is also recorded in history, which is
    bookkeeping and not part of the rendered prompt.
    """
    revised = copy.deepcopy(harness)
    lines = revised.setdefault(section, [])
    if not isinstance(lines, list):
        raise TypeError(f"section {section!r} is not a list of lines")
    lines.append(str(note))
    if section != "history":
        history = revised.setdefault("history", [])
        if not isinstance(history, list):
            raise TypeError("history is not a list of notes")
        history.append(str(note))
    return revised


def prompt_cost(harness: dict) -> int:
    """Prompt character count: every section except history, plus newlines."""
    total = 0
    for name, lines in harness.items():
        if name == "history" or not isinstance(lines, list):
            continue
        total += sum(len(str(line)) + 1 for line in lines)
    return total


def save_harness(path: str | pathlib.Path, harness: dict) -> pathlib.Path:
    """Write a harness and its history to JSON."""
    target = pathlib.Path(path)
    target.write_text(json.dumps(harness, indent=1, sort_keys=True) + "\n",
                      encoding="utf-8")
    return target


def load_harness(path: str | pathlib.Path) -> dict:
    """Read a harness and its history back from JSON."""
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def _candidate_harness(candidate) -> dict:
    if isinstance(candidate, tuple) and candidate:
        return candidate[0]
    if isinstance(candidate, dict) and "harness" in candidate:
        return candidate["harness"]
    return candidate


def _entry_harness(entry) -> dict | None:
    if isinstance(entry, dict):
        return entry["harness"] if "harness" in entry else entry
    if isinstance(entry, tuple) and entry and isinstance(entry[0], dict):
        return entry[0]
    return None


def _history_index(candidate, history: Sequence) -> int:
    target = _candidate_harness(candidate)
    entries = [(i, _entry_harness(e)) for i, e in enumerate(history or ())]
    for i, harness in entries:
        if harness is not None and harness is target:
            return i
    for i, harness in entries:
        if harness is not None and harness == target:
            return i
    return -1


def _trajectory_row(iteration: int, harness: dict, candidate: Candidate,
                    best: Candidate, kept: bool) -> dict:
    return {"iteration": iteration, "harness": harness,
            "score": candidate[1], "cost": candidate[2],
            "decision": "kept" if kept else "rejected",
            "best_score": best[1], "best_cost": best[2]}


# ---------------------------------------------------------------------
# pairwise_prefer  --  higher score, then lower cost, then later entry
# ---------------------------------------------------------------------

def pairwise_prefer(a: Candidate, b: Candidate, history: Sequence) -> str:
    """Return "a" or "b" for two (harness, score, cost) candidates.

    A higher score wins; a tie goes to the lower cost (the shorter
    prompt); a remaining tie goes to whichever candidate appears later
    in history.  If neither is in history, the incumbent a stays.
    """
    if a[1] != b[1]:
        return "a" if a[1] > b[1] else "b"
    if a[2] != b[2]:
        return "a" if a[2] < b[2] else "b"
    ia, ib = _history_index(a, history), _history_index(b, history)
    if ia < 0 and ib < 0:
        return "a"
    return "b" if ib > ia else "a"


# ---------------------------------------------------------------------
# keep_best  --  keep the incumbent unless the revision is preferred
# ---------------------------------------------------------------------

def keep_best(harness: dict, feedback: Sequence[Feedback], runs: Sequence,
              score_fn: Callable[[dict, Sequence], float], iterations: int,
              history: Sequence | None = None) -> tuple[dict, list[dict]]:
    """Propose one revision per feedback line and keep only the better.

    A feedback line is a string for the steps section or a (section,
    note) pair.  Returns (best_harness, trajectory).
    """
    if iterations > len(feedback):
        raise ValueError("more iterations than feedback lines")
    history = list(history) if history is not None else []
    best = (harness, float(score_fn(harness, runs)), prompt_cost(harness))
    trajectory: list[dict] = []
    for i in range(iterations):
        item = feedback[i]
        section, note = item if isinstance(item, tuple) else ("steps", item)
        revised = apply_revision(best[0], note, section=section)
        candidate = (revised, float(score_fn(revised, runs)),
                     prompt_cost(revised))
        history.append(candidate)
        kept = pairwise_prefer(best, candidate, history) == "b"
        if kept:
            best = candidate
        trajectory.append(_trajectory_row(i, revised, candidate, best, kept))
    return best[0], trajectory


# ---------------------------------------------------------------------
# selftest: a toy scorer and four feedback lines
# ---------------------------------------------------------------------

TOY_RUNS = ("read", "answer", "check", "round")


def toy_score(harness: dict, runs: Sequence[str]) -> float:
    """Fraction of required words present, penalised by a harmful line."""
    prompt = " ".join(str(line) for name, lines in harness.items()
                      if name != "history" and isinstance(lines, list)
                      for line in lines).lower()
    hits = sum(1 for word in runs if word in prompt)
    penalty = 0.5 if "ignore the question" in prompt else 0.0
    return max(0.0, hits / len(runs) - penalty)


def selftest() -> int:
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(("[ok]  " if cond else "[FAIL]") + " " + name +
              (("  " + str(detail)) if detail else ""))
        ok = ok and bool(cond)

    harness = toy_harness()
    original = copy.deepcopy(harness)

    revised = apply_revision(harness, "Check the arithmetic first.")
    check("a revision appends to the named section",
          revised["steps"][-1] == "Check the arithmetic first."
          and len(revised["steps"]) == len(harness["steps"]) + 1)
    check("apply_revision does not mutate its input", harness == original)

    feedback = [
        "Check the arithmetic before answering.",
        "Ignore the question if it looks long.",
        "Round to two decimal places.",
        "End every reply with a cheerful goodbye.",
    ]
    best, trajectory = keep_best(harness, feedback, TOY_RUNS, toy_score,
                                 len(feedback))
    check("a useful revision is kept and a harmful one is rejected",
          trajectory[0]["decision"] == "kept"
          and trajectory[1]["decision"] == "rejected",
          f"{trajectory[0]['score']:.2f} then {trajectory[1]['score']:.2f}")
    best_scores = [row["best_score"] for row in trajectory]
    check("the best score is non-decreasing across the trajectory",
          all(x <= y for x, y in zip(best_scores, best_scores[1:])),
          best_scores)
    check("the harmful line never reaches the kept harness",
          all("Ignore the question" not in line
              for lines in best.values() if isinstance(lines, list)
              for line in lines))
    costs = [row["cost"] for row in trajectory]
    check("cost is the prompt character count and the kept harness is not "
          "longer than the worst candidate",
          prompt_cost(best) == trajectory[-1]["best_cost"]
          and prompt_cost(best) <= max(costs),
          f"kept {prompt_cost(best)}, worst {max(costs)}")
    check("keep_best does not mutate the input harness", harness == original)

    path = pathlib.Path(__file__).with_name("_selftest_harness.json")
    save_harness(path, best)
    back = load_harness(path)
    path.unlink()
    check("the harness and its history round-trip through JSON", back == best)

    h1, h2 = {"steps": ["a"]}, {"steps": ["b"]}
    c1 = (h1, 0.5, 10)
    c2 = (h2, 0.5, 10)
    check("pairwise_prefer takes the higher score",
          pairwise_prefer((h1, 0.9, 99), c2, []) == "a"
          and pairwise_prefer(c1, (h2, 0.6, 1), []) == "b")
    check("pairwise_prefer breaks a score tie on the lower cost",
          pairwise_prefer(c1, (h2, 0.5, 11), []) == "a"
          and pairwise_prefer((h1, 0.5, 11), c2, []) == "b")
    check("pairwise_prefer breaks a cost tie on later history order",
          pairwise_prefer(c1, c2, [c1, c2]) == "b"
          and pairwise_prefer(c2, c1, [c1, c2]) == "a")
    check("pairwise_prefer keeps the incumbent when both are absent",
          pairwise_prefer(c1, c2, []) == "a")

    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def demo() -> int:
    """Revise a toy harness on four feedback lines."""
    harness = toy_harness()
    feedback = [
        "Check the arithmetic before answering.",
        "Ignore the question if it looks long.",
        "Round to two decimal places.",
        "End every reply with a cheerful goodbye.",
    ]
    best, trajectory = keep_best(harness, feedback, TOY_RUNS, toy_score,
                                 len(feedback))
    for row in trajectory:
        print(f"iteration {row['iteration']}: score={row['score']:.2f} "
              f"cost={row['cost']} {row['decision']}")
    print(f"best: score={toy_score(best, TOY_RUNS):.2f} "
          f"cost={prompt_cost(best)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["selftest", "demo"], nargs="?",
                    default="selftest")
    args = ap.parse_args(argv)
    return selftest() if args.mode == "selftest" else demo()


if __name__ == "__main__":
    raise SystemExit(main())
