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

## 19 December 2026 — cover and interior replaced after the first build was rejected

The first interior build had no cover, echoed the earlier titles' templates, and was too thin to be a
primer. The design and the cover were remade for this title:

- Cover drawn from the pool as recorded in `research/cover_draw.json` (index 13, isometric 3D). Two plates
  generated for this title alone: the stair of rounds with the measured top tier (front), the archive wall
  (back). Originals and crops are in `figures/`; the prompt record is `research/cover_prompt_front_back.json`;
  all typography is set in LaTeX in `source/cover_front.tex` and `source/cover_back.tex`.
- Interior moved to the cobalt manual: white ground, IBM Plex (Serif text, Sans Condensed display, Sans
  labels, Mono code), cobalt numeral block chapter openers, full-cobalt part pages, black-bar code panels,
  redrawn takeaway, run-it, pitfall and going-deeper boxes. Nothing of the earlier cream/Cochineal design
  or the dark Outfit design remains.
- The cream "field manual" direction recorded above is superseded and kept only as history.

## 19 December 2026 — the book filled out

The interior that was a 42-page pamphlet is now 220 pages of book: 22 chapters in four parts, 43,705
words of chapter prose, 12 numbered figures, three tables per part and more, 26 code listings
extracted from `code/`, 22 solution files, a glossary extended with nine new terms, and an index of
about eighty entries. Six more code modules were written to sit beside `harness.py` and each has its
own selftest and tests ---- `bootstrap.py`, `grpo.py`, `selfplay.py`, `evolve.py`, `revise.py`,
`telemetry.py`. The seven schematic figures were drawn in TikZ on the cobalt palette; the computed
figures were retuned to the same palette.

Numbers were checked where they were new: the RSI-Exam 1.0 page was fetched on 19 December 2026 and
records 80 tasks (35 public, 45 private), 19 systems, 1,520 rollouts of up to 12 hours, a scale from
starter 0 to reference 60 and ceiling 100, with the best system at 48.7 and the second at 47.2 [17].
That row of `research/sources.tsv` now says so, and `fig_rsi_ceiling` draws it.
