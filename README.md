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
fonts/        Cochineal, Eczar, InconsolataN, XCharter-Math, DejaVu Sans Mono (fallback)
figures/      the computed figures and the covers
output/       the built book
```

## Code

```sh
python3 code/harness.py selftest      # sealed split, pass@1, bootstrap CI, judge audit
python3 -m unittest discover -s code/tests -p "test_*.py"
```

## Status

Foundation: identity, verified source ledger (57 rows), outline (4 parts, 22 chapters), four part briefs,
and `code/harness.py` with its selftest and tests. Design direction and build pipeline follow.
