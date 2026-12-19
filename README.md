# Closing the Loop: A Primer of Iterative Self-Improvement

**Gerald Enrique Nelson Mc Kenzie** · Tico Internet LLC · 2026 First Edition

DOI: [10.5281/zenodo.25417268](https://doi.org/10.5281/zenodo.25417268) (reserved)

A primer of iterative self-improvement: the four loop families that produced results in 2025–2026, the
measurement that tells you whether a round helped, and the operations that keep a run honest. The book and
its runnable code live in this one repository, and every code listing in the book is an exact slice of a
file in [code/](code/) at the named commit.

## What is here

```
source/       the book: preamble, identity, front and back matter, parts and chapters, cover documents
code/         the runnable modules, stdlib-only, each with a selftest, and code/tests/
build/        listing extractor, manuscript gate, source generator, cover builder, verify.py
research/     sources.tsv and the ledger, outline, briefs, cover draw, corrections, research log
fonts/        IBM Plex Serif, Sans, Sans Condensed and Mono; XCharter-Math; DejaVu Sans Mono (fallback)
figures/      the computed figures and the covers
output/       the built book
```

## Code

```sh
python3 code/harness.py selftest        # Part I: sealed split, pass@1, bootstrap CI, judge audit
python3 code/bootstrap.py selftest      # Part II: filter-and-finetune on a toy verifier
python3 code/grpo.py selftest           # Part II: group advantages, clipped loss, a toy policy
python3 code/selfplay.py selftest       # Part II: questioner, responder, verifier; calibration
python3 code/evolve.py selftest         # Part III: archive, mutation, sandboxed evaluator
python3 code/revise.py selftest         # Part III: pairwise harness revision, keep-best
python3 code/telemetry.py selftest      # Part IV: diversity, duplication, budget accounting
python3 -m unittest discover -s code/tests -p "test_*.py"
```

## Build

```sh
./build.sh                # the full gate: listings, manuscript, LaTeX, index, verify
./build.sh --no-gate      # the same build without the manuscript gate
```

The built book is [output/Closing-the-Loop.pdf](output/Closing-the-Loop.pdf).

## Status

The preface, twenty-two chapters in four parts, the solutions appendix, the glossary, the sources and the
index are in `source/`; the seven code modules are in `code/`; the figures and the two cover plates are in
`figures/`. A change to a fact goes into `research/sources.tsv` and `research/corrections.md` first.
