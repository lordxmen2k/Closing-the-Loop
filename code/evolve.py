"""evolve.py -- evolve programs, and treat the evaluator as the product.

Part III of *Closing the Loop: A Primer of Iterative Self-Improvement*.

Programs are short Python expressions scored on a fixed table of test
inputs.  A MAP-Elites archive keeps the best program per behavioural
cell, mutation proposes neighbours, and every candidate is judged by an
evaluator that runs in a child interpreter.

  - local mutations: operators, swaps, constants, parentheses, duplicates;
  - an archive keyed by length and addition count;
  - an evaluator with a length cap, a restricted namespace and a timeout;
  - an evolution loop that records the best score and occupancy.

Standard library only.  The test table is a plain list of cases, so the
selftest runs offline and the evaluator is the deliverable.

Run:
    python3 code/evolve.py selftest
    python3 code/evolve.py demo
"""

from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Sequence


# ---------------------------------------------------------------------
# programs, cases and results
# ---------------------------------------------------------------------

@dataclass(frozen=True)
class Case:
    """One test input (variable values) and the expected value."""
    inputs: dict[str, float]
    expected: float


@dataclass(frozen=True)
class EvalResult:
    """The evaluator's verdict on one program."""
    score: float
    ok: bool
    error: str = ""


TARGET_CASES: list[Case] = [
    Case({"a": 1.0, "b": 2.0}, 3.0),
    Case({"a": 3.0, "b": 0.0}, 3.0),
    Case({"a": 2.0, "b": 3.0}, 8.0),
    Case({"a": 4.0, "b": 5.0}, 24.0),
    Case({"a": 5.0, "b": 2.0}, 15.0),
    Case({"a": 0.0, "b": 4.0}, 0.0),
]

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|[0-9]+(?:[.][0-9]+)?|[-+*/()]")


def _tokens(program: str) -> list[str]:
    return _TOKEN_RE.findall(program)


def _atom_spans(tokens: list[str]) -> list[tuple[int, int]]:
    """Spans of top-level operands: a name/number or a balanced group."""
    spans: list[tuple[int, int]] = []
    i = 0
    while i < len(tokens):
        if tokens[i] == "(":
            depth = 0
            for j in range(i, len(tokens)):
                if tokens[j] == "(":
                    depth += 1
                elif tokens[j] == ")":
                    depth -= 1
                if depth == 0:
                    spans.append((i, j + 1))
                    i = j + 1
                    break
            else:
                i += 1
        elif tokens[i] not in "+-*/)":
            spans.append((i, i + 1))
            i += 1
        else:
            i += 1
    return spans


def _swap_atoms(tokens: list[str],
                pair: Sequence[tuple[int, int]]) -> str:
    (a0, a1), (b0, b1) = sorted(pair)
    return "".join(tokens[:a0] + tokens[b0:b1] + tokens[a1:b0]
                   + tokens[a0:a1] + tokens[b1:])


def _parenthesise(tokens: list[str], span: tuple[int, int]) -> str:
    a0, a1 = span
    if tokens[a0] == "(" and tokens[a1 - 1] == ")":
        return "(" + "".join(tokens) + ")"
    return "".join(tokens[:a0] + ["("] + tokens[a0:a1]
                   + [")"] + tokens[a1:])


# ---------------------------------------------------------------------
# mutate  --  one local edit to a program string
# ---------------------------------------------------------------------
def mutate(program: str, rng: random.Random, max_len: int = 80) -> str:
    """Apply one local mutation: replace an operator, swap two operands,
    add or subtract a small constant, parenthesise a subterm, or duplicate
    a subterm.  The result is length-capped and always compiles."""
    tokens = _tokens(program)
    if not tokens:
        return program
    atoms = _atom_spans(tokens)
    kind = rng.choice(("operator", "swap", "constant", "paren",
                       "duplicate", "duplicate"))
    if kind == "operator" and any(t in "+-*/" for t in tokens):
        i = rng.choice([j for j, t in enumerate(tokens) if t in "+-*/"])
        tokens[i] = rng.choice([o for o in "+-*/" if o != tokens[i]])
        out = "".join(tokens)
    elif kind == "swap" and len(atoms) >= 2:
        out = _swap_atoms(tokens, rng.sample(atoms, 2))
    elif kind == "constant":
        out = f"{program}{rng.choice('+-')}{rng.randint(1, 3)}"
    elif kind == "paren" and atoms:
        out = _parenthesise(tokens, rng.choice(atoms))
    elif kind == "duplicate" and atoms:
        a0, a1 = rng.choice(atoms)
        out = program + rng.choice("+-*") + "".join(tokens[a0:a1])
    else:
        return program
    return out if len(out) <= max_len else program


# ---------------------------------------------------------------------
# the archive
# ---------------------------------------------------------------------

GRID = (4, 4)


def descriptor(program: str) -> tuple[int, int]:
    """The behavioural descriptor: length mod 4 and the number of additions."""
    return (len(program) % 4, min(program.count("+"), 3))


class Archive:
    """A MAP-Elites grid keyed by descriptor: one best program per cell."""

    def __init__(self, width: int = GRID[0], height: int = GRID[1]):
        self.width = width
        self.height = height
        self.store: dict[tuple[int, int], tuple[str, float]] = {}

    def clip(self, cell: tuple[int, int]) -> tuple[int, int]:
        """Clip a descriptor into the grid."""
        return (min(max(int(cell[0]), 0), self.width - 1),
                min(max(int(cell[1]), 0), self.height - 1))

    # -----------------------------------------------------------------
    # evolve-archive  --  insert the best per cell and sample a parent
    # -----------------------------------------------------------------
    def insert(self, program: str, score: float,
               descriptor: tuple[int, int]) -> bool:
        """Keep the best program per cell; true when the cell was written."""
        cell = self.clip(descriptor)
        current = self.store.get(cell)
        if current is None or score >= current[1]:
            self.store[cell] = (program, score)
            return True
        return False

    def sample_parent(self, rng: random.Random) -> str:
        """Pick an occupied cell with probability proportional to its score."""
        if not self.store:
            raise ValueError("empty archive")
        cells = sorted(self.store)
        weights = [max(self.store[c][1], 1e-6) for c in cells]
        cell = rng.choices(cells, weights=weights, k=1)[0]
        return self.store[cell][0]

    def best(self) -> tuple[str, float]:
        """The highest-scoring program and its score."""
        if not self.store:
            raise ValueError("empty archive")
        return max(self.store.values(), key=lambda entry: entry[1])

    def occupancy(self) -> int:
        return len(self.store)


# ---------------------------------------------------------------------
# evaluate  --  score a program in a child interpreter
# ---------------------------------------------------------------------

_CHILD = (
    "import json, sys\n"
    "p = json.loads(sys.stdin.read())\n"
    "safe = {'abs': abs, 'min': min, 'max': max, 'round': round}\n"
    "out = []\n"
    "for case in p['cases']:\n"
    "    try:\n"
    "        env = dict(case['inputs'])\n"
    "        out.append(float(eval(p['program'], {'__builtins__': safe}, env)))\n"
    "    except Exception as exc:\n"
    "        out.append({'error': type(exc).__name__})\n"
    "print(json.dumps(out))\n"
)


# ---------------------------------------------------------------------
# evolve-evaluator  --  length cap, compile check, child run, score
# ---------------------------------------------------------------------
def evaluate(program: str, tests: Sequence[Case], timeout: float = 1.0,
             max_len: int = 200) -> EvalResult:
    """Score the fraction of tests answered within 1e-9, in a child interpreter."""
    if len(program) > max_len:
        return EvalResult(0.0, False, "too long")
    try:
        compile(program, "<program>", "eval")
    except SyntaxError as exc:
        return EvalResult(0.0, False, f"syntax error: {exc.msg}")
    payload = json.dumps({"program": program, "cases": [
        {"inputs": c.inputs, "expected": c.expected} for c in tests]})
    try:
        proc = subprocess.run([sys.executable, "-I", "-c", _CHILD],
                              input=payload, text=True, capture_output=True,
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        return EvalResult(0.0, False, "timeout")
    if proc.returncode != 0:
        return EvalResult(0.0, False, "child failed")
    hits, errors = 0, set()
    for row, case in zip(json.loads(proc.stdout), tests):
        if isinstance(row, dict):
            errors.add(str(row.get("error", "error")))
        elif abs(row - case.expected) <= 1e-9:
            hits += 1
    score = hits / len(tests) if tests else 0.0
    return EvalResult(score, True, ", ".join(sorted(errors)))


# ---------------------------------------------------------------------
# the evolution loop
# ---------------------------------------------------------------------

def evolve(target_tests: Sequence[Case], seed_program: str, generations: int,
           rng: random.Random, *, timeout: float = 1.0,
           max_len: int = 200) -> list[dict]:
    """Mutate a sampled archive parent, evaluate, and record the best per generation."""
    archive = Archive()
    seed = evaluate(seed_program, target_tests, timeout=timeout, max_len=max_len)
    archive.insert(seed_program, seed.score, descriptor(seed_program))
    history: list[dict] = []
    for generation in range(generations):
        parent = archive.sample_parent(rng)
        child = mutate(parent, rng)
        result = evaluate(child, target_tests, timeout=timeout, max_len=max_len)
        if result.ok:
            archive.insert(child, result.score, descriptor(child))
        best_program, best_score = archive.best()
        history.append({
            "generation": generation,
            "parent": parent,
            "program": child,
            "score": result.score,
            "best": best_score,
            "best_program": best_program,
            "occupancy": archive.occupancy(),
        })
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

    rng = random.Random(3)
    program = "a+b"
    compiles = True
    for _ in range(300):
        program = mutate(program, rng)
        try:
            compile(program, "<mutant>", "eval")
        except SyntaxError:
            compiles = False
            break
    check("mutate always returns a string that compiles",
          compiles and isinstance(program, str) and len(program) <= 80,
          f"program={program!r}")

    cases = [Case({"a": 2.0, "b": 3.0}, 8.0),
             Case({"a": 4.0, "b": 5.0}, 24.0)]
    right = evaluate("a*b+a", cases, timeout=2.0)
    wrong = evaluate("a+b", cases, timeout=2.0)
    check("the evaluator scores a correct program 1.0 and a wrong one 0.0",
          right.score == 1.0 and right.ok and wrong.score == 0.0 and wrong.ok,
          f"right={right.score} wrong={wrong.score}")

    too_long = evaluate("a" * 260, cases)
    check("an over-long program is rejected with ok=False",
          not too_long.ok and too_long.score == 0.0 and too_long.error == "too long",
          too_long.error)
    broken = evaluate("1/0", cases)
    check("a 1/0 program scores 0.0 with the error recorded",
          broken.score == 0.0 and broken.error == "ZeroDivisionError",
          broken.error)

    start = time.perf_counter()
    sneaky = evaluate('__import__("time").sleep(5)', cases, timeout=0.5)
    elapsed = time.perf_counter() - start
    check("a restricted import is refused or timed out without a hang",
          sneaky.score == 0.0 and bool(sneaky.error) and elapsed < 2.5,
          f"error={sneaky.error!r} elapsed={elapsed:.2f}s")

    archive = Archive()
    archive.insert("a+b", 0.5, descriptor("a+b"))
    archive.insert("b+a", 0.9, descriptor("a+b"))
    archive.insert("c+d", 0.1, descriptor("a+b"))
    check("the archive keeps only one entry per cell",
          archive.occupancy() == 1 and archive.best() == ("b+a", 0.9),
          archive.best())
    for k in range(40):
        archive.insert("a" * (k + 1), k / 40.0, (k % 4, k))
    check("occupancy never exceeds the grid size",
          archive.occupancy() <= archive.width * archive.height,
          f"{archive.occupancy()} <= {archive.width * archive.height}")

    history = evolve(TARGET_CASES, "a+b", 40, random.Random(11), timeout=2.0)
    best_program, best_score = history[-1]["best_program"], history[-1]["best"]
    check("evolve reaches a*b+a from a+b within 40 generations (seed 11)",
          best_score == 1.0 and evaluate(best_program, TARGET_CASES).score == 1.0,
          f"best={best_program!r} score={best_score}")
    check("the recorded best score never decreases",
          all(history[i]["best"] >= history[i - 1]["best"]
              for i in range(1, len(history))))

    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def demo() -> int:
    """Forty generations from a+b toward a*b+a."""
    history = evolve(TARGET_CASES, "a+b", 40, random.Random(11))
    print(f"{'gen':>4}  {'best':>5}  {'occ':>3}  best program")
    for row in history:
        print(f"{row['generation']:4d}  {row['best']:5.2f}  "
              f"{row['occupancy']:3d}  {row['best_program']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["selftest", "demo"], nargs="?",
                    default="selftest")
    args = ap.parse_args(argv)
    return selftest() if args.mode == "selftest" else demo()


if __name__ == "__main__":
    raise SystemExit(main())
