# Writing brief — Closing the Loop

A primer of iterative self-improvement. Four parts, 22 chapters, one repository holding the book and the
code. Facts current as of 19 December 2026. DOI 10.5281/zenodo.25417268 (reserved).

## The argument in one paragraph

A policy generates candidates, a scoring rule ranks them, and the winners are folded into the next round
as supervised data, preference pairs, reward signal or an archive entry. The 2025–2026 record says those
gains are real and smaller than advertised: a meta-analysis of 55 studies finds log-odds of a correct
answer up by 0.35 across multiple rounds, 0.18 for one round and 0.63 for online RL, with intervals that
include losses and no acceleration. The binding constraint is the scorer. So the primer teaches
measurement first (Part I), the four loop families that work (Parts II and III), and the operations that
keep a run honest (Part IV).

## Promises the book keeps, chapter by chapter

1. A reader can build a hidden-test harness that scores any loop on unseen items before and after a round,
   and refuses a comparison that is not at matched budget (Part I).
2. A reader can train a 3B–8B open model with GRPO on one GPU, or run filter-and-finetune, and report a
   matched-budget evaluation (Part II).
3. A reader can run an evolutionary search over a scored program, write the evaluator it needs, and run
   a prompt-level revision loop without touching weights (Part III).
4. A reader can cost a run, log it, state its limits, and decide against looping when the scorer is the
   weak part (Part IV).

## Rules

- Register, length and LaTeX: see `research/HOUSE_STYLE.md`.
- Numbers come from `research/sources.tsv` only, cited `[n]`.
- Code is quoted by the build from `code/` as a slice with its path and line range; a writer names the
  listing key from the brief, never retypes code.
- Each chapter: lead paragraph, at least one listing, at least one numbered table, at least one takeaway
  box, a closing takeaway or pitfall box, four to six exercises, three or more index entries, at least one
  citation. A chapter with all of these runs to six to ten pages.
- The book names no production detail (no tool names for how the book was built, no model names for its
  production) and no 'Mavis'/'MiniMax' anywhere.
- No runs of our own are reported as evidence.

## Parts

- Part I — Measure Before You Loop (chapters 1–6). Harness: `code/harness.py`.
- Part II — Loops That Change the Weights (chapters 7–12). Code: `code/bootstrap.py`, `code/grpo.py`,
  `code/selfplay.py`.
- Part III — Loops Over Programs and Harnesses (chapters 13–17). Code: `code/evolve.py`, `code/revise.py`.
- Part IV — Operations, Compute, and Limits (chapters 18–22). Code: `code/telemetry.py`.

## Budget

22 chapters at 1,700–2,150 words = 41,000–47,000 words of chapter prose; target 43,000. The gate floor
is 40,000 words of prose (listings excluded).
