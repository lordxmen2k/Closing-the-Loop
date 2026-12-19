# Brief — the chapter writers

You are writing chapters of *Closing the Loop: A Primer of Iterative Self-Improvement* in the repository
`/workspace/Closing-the-Loop`. Author: Gerald Enrique Nelson Mc Kenzie. Imprint: Tico Internet LLC.
Facts current as of 19 December 2026.

## Read first, in this order

1. `research/HOUSE_STYLE.md` — the register, the chapter contract, the design of the book, the LaTeX traps.
2. `research/writing_brief.md` — the argument and what the book promises.
3. `source/chapters/ch01.tex` and `source/solutions/ch01.tex` — the exemplar. Match its shape exactly:
   `\chapter{}`, `\label{ch:NN}`, `\markboth{}`, `\chapterlead{}`, numbered sections, a listing, a table,
   a figure where the brief names one, a box, `\begin{exercises}` with `\exercise{label}{text}`.
4. `research/briefs/partN.md` — your part's brief: which chapter must do what, which listings and figure
   are yours, and which ledger rows to use.
5. `source/preamble.tex` — the macros that exist.
6. **The numbers:** `/workspace/.research/iterative-self-improvement/mavis-deep-research/20261219_063108_iterative-self-improvement/final_turn_001.md`
   is the research report behind the book. Its bracketed numbers are the citation numbers and they match the
   rows of `research/sources.tsv`. Take every quantitative claim from that report, cite `[n]`, and do not
   invent, round differently, or extend a number. If a claim has no number in the report, write it without
   one. Where the report records a negative or null result, say so in the same sentence as the number.

## The contract per chapter

- 1,700–2,150 words of prose (the checker counts prose only: listings do not count).
- A chapter opens with `\chapterlead{...}`: one or two sentences on what the reader can do after it.
- At least one `\listing{key}` drawn from the manifest (never retype code), placed where the prose is
  about that code.
- At least one numbered **table**: `\begin{table}[H]\centering\caption{...}\label{tab:NN-name}
  \begingroup\small\begin{tabularx}{\textwidth}{@{}P{0.95in} P{1.55in} P{1.55in}@{}} ... \end{tabularx}
  \endgroup\end{table}` (2–4 columns, `\toprule\midrule\bottomrule`, `\hyphenpenalty=10000`), referred
  to with `\tabref{tab:NN-name}`.
- At least one box: `takeaway` or `pitfall` (`runthis` and `deeper` are useful extras). End the chapter on
  a takeaway or a pitfall box.
- `\begin{exercises}` ... `\end{exercises}` with **four to six** `\exercise{ex:NN-k}{...}`, each with a
  matching `\solution{ex:NN-k}{...}` in `source/solutions/chNN.tex`. Labels must be unique across the whole
  book. A solution is a sentence or two: where the exercise asks for a number, the number and the check that
  produced it.
- At least three `\idx{...}` entries. `\idx` is silent: the word must stand outside the brackets,
  `the verifier \idx{verifier} is`.
- At least one citation `[n]`; in practice cite every number.
- British spelling. No banned strings: PLACEHOLDER, TODO, Mavis, MiniMax. No production detail about how the
  book was built. The book reports no runs of its own as evidence.

## Files you own and files you must not touch

You own `source/chapters/chNN.tex` and `source/solutions/chNN.tex` for your chapters and nothing else.
Do not edit `research/listings.tsv`, `source/preamble.tex`, `source/body.tex`, another writer's chapter,
any script in `build/`, or anything in `code/`.

## The check you run

    python3 build/check_chapter.py NN     # for each of your chapters

It must print `PASS`. It checks the chapter title, label, lead, a listing, a box, four to six exercises,
three index entries, a citation, and that each exercise has a solution. Run it on each chapter before you
report. Do not run the whole-book build; another writer's chapters may still be missing.

## Listing keys you may use

The keys and what each slice shows are listed in your part brief, and in `research/listings.tsv` with the
file and line range. Use only the keys your brief names for your chapters.

## Figures you may place

Only the figure names your part brief names for your chapter, as

    \begin{figure}[H]
    \centering
    \includegraphics[width=\textwidth]{../figures/fig_name.pdf}
    \caption{What the picture shows.}
    \label{fig:name}
    \end{figure}

referred to with `\figref{fig:name}`. The plate has no lettering of its own, so the caption must say what
the reader is looking at.

## Report back

For each chapter: the word count printed by the checker, the listings and figure used, the table label, the
number of exercises, and anything you could not source from the report.
