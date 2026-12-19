# Research log — Closing the Loop

Chronological record of the decisions behind the primer. Facts current as of 19 December 2026.

## 19 December 2026

- Deep research report delivered at
  `.research/iterative-self-improvement/mavis-deep-research/20261219_063108_iterative-self-improvement/final_turn_001.md`
  (57 references, descending from 37 research refs plus a repository addendum). It is the research pass for this book.
- Reserved DOI 10.5281/zenodo.25417268 supplied by the owner. It does not resolve until the Zenodo record is published;
  doi.org returns 404 on 19 December 2026, which is expected (series practice).
- Owner directives recorded 19 December 2026:
  - one repository holds the book and the code, the same pattern as the previous titles (The-Bounded-Loop,
    One-Person-Company, Rattle-Book);
  - cover style and interior format must differ from the earlier books so that each title feels different;
  - the book is a primer of techniques that can be applied right away.
- Research pass re-run for the ledger: all 29 distinct arXiv identifiers cited in the report resolved through the
  arXiv API on 19 December 2026, with titles compared. All repositories cited in the addendum had been resolved through
  the GitHub API on the same date (licence and last-push recorded in the report).
- Working title chosen for the scaffold: *Closing the Loop: A Primer of Iterative Self-Improvement*. The title is
  submitted to the owner for locking; if it changes, `source/identity.tex`, the repo directory name and this file change
  in one pass.
- Cover style drawn at random from the house pool of 14, seed 3546230861, index 13: **isometric 3D**. Recorded in
  `research/cover_draw.json`.
- Design direction for this title (see `research/HOUSE_STYLE.md`): a light-paper field manual — cream ground, ink text,
  one vermilion accent, Cochineal body, Eczar display, Inconsolata code — chosen to differ from the dark-ground
  Outfit and Libertinus titles.
- Code modules planned in `code/`: `harness.py`, `grpo.py`, `bootstrap.py`, `selfplay.py`, `evolve.py`, `revise.py`,
  `telemetry.py`; each stdlib-only with an offline `selftest`, each exercisable from the book.
