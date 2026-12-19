# Brief — the six code modules (Parts II–IV)

You are writing runnable code for *Closing the Loop: A Primer of Iterative Self-Improvement*
(repository `/workspace/Closing-the-Loop`). The seven modules of the book are `harness.py` (Part I, already
written) and the six described below. Read `code/harness.py` and `code/tests/test_harness.py` first: they are
the style exemplar.

## Hard rules for every module

- **Standard library only.** No numpy, no network, no file writes outside the repository.
- **Deterministic.** Every random draw comes from a `random.Random(seed)` with a literal seed.
- Python 3.11+, `from __future__ import annotations`, dataclasses, `typing` hints.
- **Module docstring** of this shape:

        """<name>.py -- <one-line mission>.

        Part <N> of *Closing the Loop: A Primer of Iterative Self-Improvement*.

        <two or three sentences: what the module promises>

        <a short bullet list of the things it does>

        Standard library only.  <what is injected as a plain callable so the selftest runs offline>

        Run:
            python3 code/<name>.py selftest
            python3 code/<name>.py demo
        """

- A `check(name, ok, detail="")` helper that prints one line per check; `selftest() -> int` ends with
  `print("selftest:", "PASS" if ok else "FAIL")` and returns 0 or 1; `demo() -> int` prints a short readable
  table; `main(argv=None)` uses argparse with choices `selftest` and `demo`, default `selftest`.
- British spelling in all prose. No emoji.
- **A function named as a LISTING SLICE** carries this banner above it and must be short enough to typeset as
  one listing (aim for 12–28 lines, never more than 32):

        # ---------------------------------------------------------------------
        # <function name>  --  <one line>
        # ---------------------------------------------------------------------

  The slice is the function's `def` line through the line before the next top-level definition or banner,
  including its docstring.
- Tests in `code/tests/test_<module>.py`, plain `unittest`, importing the module the way
  `code/tests/test_harness.py` does. At least eight assertions: the selftest claims plus two edge cases.
- Run `python3 code/<module>.py selftest`, `python3 code/<module>.py demo` and
  `python3 -m unittest discover -s code/tests -p "test_*.py"`; all must pass.
- **Do not edit any file other than the modules and tests named in your task.** Never edit
  `research/listings.tsv`, `source/`, `build/`, or another writer's module. Report the listing slices back:
  key, first line, last line, one sentence.

## code/bootstrap.py — Part II, chapter 7 (filter, then fine-tune)

A toy task: `Item(id: str, prompt: int, gold: int)`; the answer is a string. A *policy* is a plain callable
`policy(item) -> str` producing a candidate; a *verifier* is `verifier(item, candidate) -> bool`.

- `normalise(text) -> str`: collapse whitespace, lowercase, strip.
- `dedupe(candidates) -> tuple[list[str], int]`: keep the first occurrence of each normalised candidate; return
  `(kept, n_dropped)`. **Listing slice `bootstrap-dedup`.**
- `RoundRecord` dataclass: round, n_sampled, n_accepted, n_train, n_dropped, dev_pass, guard.
- `sample_round(policy, items, verifier, samples_per_prompt, rng) -> tuple[list[tuple[Item, str]], int]`:
  draw `samples_per_prompt` candidates per item, keep the verified ones, return `(accepted, n_sampled)`.
  **Listing slice `bootstrap-round`.**
- A toy policy table `dict[int, dict[str, int]]` (prompt id → answer → weight) with a seeded re-roll, and
  `finetune(table, accepted, lr=0.5)` that sharpens the weights toward accepted answers.
- `run_bootstrap(table, items, dev_items, verifier, rounds, samples_per_prompt, rng, guard=0)`: each round
  samples, verifies, dedupes (the training set is the deduped accepted answers), fine-tunes, then measures dev
  pass@1. `guard` is the matched-budget guard: the samples charged in a round must equal
  `samples_per_prompt * len(items)`, else raise `ValueError`.
- Selftest: dedupe removes a planted duplicate block with the right count; `n_sampled` equals
  `samples_per_prompt * len(items)` every round; dev pass@1 rises from the first round to the last and never
  passes 1.0; duplicate-heavy sampling gives `n_train < n_accepted`; a guard mismatch raises `ValueError`; the
  same seed gives the same history.
- Demo: one line per round — sampled, accepted, train, dev pass.

## code/grpo.py — Part II, chapters 8 and 9 (group-relative policy optimisation; rewards you can check)

- `group_advantages(rewards, eps=1e-6) -> list[float]`: the group mean is the baseline;
  `(r - mean) / (std + eps)` with the population std (divide by n). A zero-variance group returns zeros.
  **Listing slice `grpo-group-advantages`.**
- `clipped_surrogate(ratio, advantage, clip=0.2) -> float`: `min(ratio*adv, clip(ratio, 1-clip, 1+clip)*adv)`.
- `kl_k3(new_logp, ref_logp)`: `exp(delta) - delta - 1` with `delta = ref - new`, clamped so it cannot
  overflow; note in the docstring that TRL's documented default `beta` is 0.0, so the KL term is off unless
  asked for.
- `grpo_loss(old_logp, new_logp, ref_logp, advantages, clip=0.2, beta=0.0) -> dict`: mean of the negative
  clipped surrogate over tokens plus `beta` times the mean k3 KL; returns loss, surrogate and kl.
  **Listing slice `grpo-loss`.**
- `toy_train(steps=200, n_prompts=8, group_size=8, lr=0.5, clip=0.2, beta=0.0, seed=7) -> list[dict]`: a toy
  categorical policy over four actions per prompt (logits); reward 1.0 for the gold action, 0.0 otherwise;
  each step samples a group per prompt, computes group advantages, and applies the exact gradient of the
  clipped surrogate with respect to the logits (with `old_logp` fixed at the step's start, the gradient at
  ratio 1 is `adv` times onehot minus softmax), plus the k3 gradient when `beta > 0`; plain SGD update.
  Record per step the mean reward, loss, kl and mean absolute ratio deviation. **Listing slice
  `grpo-toy-train`** (the loop body only).
- Selftest: advantages of `[1, 0, 0, 0]` match a hand-computed value and sum to about zero; a zero-variance
  group returns zeros; `clipped_surrogate` stops growing outside the clip range; `kl_k3` is 0 at `delta=0`
  and positive otherwise; `grpo_loss` at ratio 1 with `beta=0` equals minus the mean advantage; `toy_train`
  raises mean reward above 0.9; `beta > 0` keeps kl far below the `beta=0` run; every recorded loss is finite.
- Demo: reward, loss and kl at steps 0, 50, 100, 150, 200.

## code/selfplay.py — Part II, chapter 10 (self-play from zero data)

Toy world: questions are small integer expressions with a `difficulty` equal to the number of terms. The
questioner proposes a difficulty, the responder answers with a skill table `solve_rate[difficulty]`, the
verifier compares with the exact value.

- Three role callables with clear docstrings: `questioner(rng, difficulty) -> Question` (dataclass with
  `text`, `gold`, `difficulty`), `responder(question, skill, rng) -> str`, `verifier(question, answer) -> bool`.
  **Listing slice `selfplay-roles`** (keep to about 26 lines: the three roles).
- `calibrate(rates: dict[int, float], target=0.5, band=0.2) -> tuple[int, float, str]`: choose the difficulty
  whose solve rate is nearest the target; return a status string `"kept"`, `"too easy"` (above target+band)
  or `"too hard"` (below target-band). **Listing slice `selfplay-calibrate`.**
- `novelty_filter(questions, seen, threshold=0.8) -> tuple[list[Question], int]`: normalised token Jaccard
  similarity; keep a question when its greatest similarity to anything in `seen` is below the threshold;
  return `(kept, n_rejected)`. **Listing slice `selfplay-novelty`.**
- A short loop `selfplay(rounds, rng, novelty=True, target=0.5)` that calibrates difficulty, generates
  questions, filters novelty, has the responder attempt them, updates the skill table from the outcomes, and
  records per round: mean difficulty, solve rate, rejection rate.
- Selftest: calibration never aims at a difficulty solved at 1.0 or 0.0; a planted near-duplicate is rejected
  and a fresh question kept; the loop raises the solve rate on the calibrated band; without novelty filtering
  the rejection-free question pool saturates (the duplicate fraction of generated questions is measurably
  higher than with filtering); everything repeatable from the seed.
- Demo: per round — difficulty, solve rate, rejection rate.

## code/evolve.py — Part III, chapters 13 and 14 (evolution of programs; the evaluator is the product)

Programs are short Python expressions (for example `a + b`) evaluated on a fixed table of test inputs.

- `mutate(program, rng) -> str`: a menu of local mutations — replace an operator (`+ - * /`), swap two
  operands, add or subtract a small constant, wrap a subexpression in parentheses, duplicate a subterm — one
  mutation per call, deterministic from the `rng`, length-capped. **Listing slice `evolve-mutate`.**
- `Archive`: a MAP-Elites grid keyed by a behavioural descriptor `(len(program) % 4, program.count("+"))`
  clipped to the grid; `insert(program, score, descriptor)` keeps the best score per cell;
  `sample_parent(rng)` weights the occupied cells by score; `best()`; `occupancy()`; `store` dict.
  **Listing slice `evolve-archive`** (the insert and parent-sampling methods).
- `evaluate(program, tests, timeout=1.0, max_len=200) -> EvalResult(score, ok, error)`: reject an over-long
  program, reject a program that fails to compile, then run the compiled expression on the test inputs in a
  child interpreter (`subprocess.run([sys.executable, "-I", "-c", ...], timeout=timeout)`) with a restricted
  namespace, and score the fraction of tests within `1e-9`. A timeout is caught and scored 0.0 with
  `error="timeout"`. **Listing slice `evolve-evaluator`.**
- `evolve(target_tests, seed_program, generations, rng, ...) -> list[dict]`: mutate a sampled parent,
  evaluate, insert into the archive if the score is at least the cell's current best, record the best score
  and occupancy per generation.
- Selftest: `mutate` always returns a string that compiles; the evaluator scores a correct program 1.0 and a
  wrong one 0.0; an over-long program is rejected with `ok=False`; a `1/0` program is scored 0.0 with the
  error recorded; a timeout is caught (use `__import__("time").sleep(5)`, which the restricted namespace
  must refuse — accept either a refusal or a timeout, but no crash and no hang longer than `timeout + 2`
  seconds); the archive keeps only one entry per cell and `occupancy()` never exceeds the grid size;
  `evolve` reaches the target expression `a*b+a` from `a+b` within 40 generations with seed 11.
- Demo: per generation — best score, occupancy, best program.

## code/revise.py — Part III, chapter 15 (revising the harness, no weight updates)

A harness is a plain dict of prompt sections plus a `history` list of notes; it is saved and loaded as JSON.

- `apply_revision(harness, note, section="steps") -> dict`: return a new harness with the note appended to
  the named section's list of lines; never mutates the input.
- `pairwise_prefer(a, b, history) -> str`: compare two candidates `(harness, score, cost)` — the higher score
  wins; on a tie the lower cost (shorter prompt) wins; on a tie the later entry in `history` wins; return
  `"a"` or `"b"`. **Listing slice `revise-pairwise`.**
- `keep_best(harness, feedback, runs, score_fn, iterations, history=None) -> tuple[dict, list[dict]]`: each
  iteration proposes a revision from the next feedback line, scores it on `runs`, prefers the better of the
  current best and the candidate, and records harness, score, cost and the decision. The best is never
  replaced by a worse revision. **Listing slice `revise-keep-best`.**
- Selftest: a revision that adds a useful line is kept and a harmful one is rejected; the score is
  non-decreasing across the trajectory; cost is prompt character count and the kept harness is never longer
  than the worst candidate seen; the history file round-trips through JSON; the input harness is not mutated;
  `pairwise_prefer` breaks ties on cost first and then on history order.
- Demo: per iteration — score, cost, kept or rejected.

## code/telemetry.py — Part IV, chapter 19 (budgets, telemetry, and the cost of knowing)

- `diversity(samples: Sequence[str], max_pairs=4000) -> dict`: return n, unique_ratio (distinct normalised
  samples over n), mean pairwise Jaccard distance over a deterministic cap of pairs, and `entropy_bits` of
  the token distribution. **Listing slice `telemetry-diversity`.**
- `duplicate_rate(samples, threshold=0.8) -> float`: the fraction of samples whose nearest neighbour reaches
  the similarity threshold.
- `BudgetLedger`: fields for samples spent, tokens in, tokens out, calls, gpu_seconds; `charge(...)` adds a
  spend; `remaining(cap)`; `refuse_if_over(cap, what)` raises `BudgetError`; `evaluation_charge(...)`
  records the cost of judging separately from the cost of training, because the evaluation budget is a
  first-class cost; `to_json`/`from_json`; `summary()`. **Listing slice `telemetry-budget`** (the charge
  and refuse methods).
- Selftest: identical samples give `unique_ratio == 1/n`; distinct samples give 1.0; the entropy of a
  one-token corpus is 0 bits and of a balanced corpus is 1 bit; `duplicate_rate` separates a duplicated
  corpus from a varied one; the ledger refuses a spend past the cap and leaves the ledger unchanged when it
  refuses; a JSON round-trip returns equal totals; the evaluation charge is reported separately from the
  training charge and the two sum to the total.
- Demo: a corpus of varied and duplicated samples through `diversity`, then a ledger charged past its cap.
