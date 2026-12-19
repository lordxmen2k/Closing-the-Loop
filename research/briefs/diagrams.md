# Brief — the seven remaining schematic figures

Add seven functions to `build/make_diagrams.py` and register them in the `DRAW` dict. Each returns one
`\begin{tikzpicture}...\end{tikzpicture}` string built from the same palette as `fig_loop_stages`:

    panel  #EEF2FB   (fill)
    ink    #0E1014   (main text, and the black bar)
    inkdim #5B6169   (sub-labels)
    accent #0D2BD6   (cobalt: arrows that matter, the measured thing)
    quiet  #0E1014   (secondary arrows, at 0.7pt)
    rule   #C8CEDA   (box outlines and hairlines)

Fonts: the preamble already sets the main font to IBM Plex Sans Condensed SemiBold; use
`\scriptsize`, `\footnotesize` or `\small` only, and no math unless trivial (`$+$`, `$-$,
`$\times$` are fine; no symbols outside ASCII except the arrows the preamble already loaded,
`-{Stealth[...]}`).

Rules for every figure:
- **No caption, no title, no figure number** inside the picture: the chapter sets the caption.
- Width must be at most **4.35 in** (the text block is 4.5 in); height at most 2.6 in.
- No text may overlap a line, an arrow or another label. Leave clear space.
- Keep the label text exactly as given below, because the chapters refer to it. British spelling.
- No lettering may be set in anything but the condensed face; no bold titles inside the figure.
- Build with `python3 build/make_diagrams.py <name>`; the script writes `figures/<name>.pdf`. Then render
  with `pdftoppm -png -r 120 figures/<name>.pdf /workspace/.preview/<name>` and look at the PNG to confirm
  nothing collides or is clipped. Fix and rebuild until clean. Do not touch the other figures.

## fig_harness_split (chapter 3)
Two unequal blocks side by side, showing what a sealed split is.
- Left block, ruled and filled `panel`: labelled "dev split" above, and inside, in `inkdim`
  "the loop may see it: many passes". A small cobalt loop arrow (an arc with an arrowhead) sits inside it.
- Right block, drawn with a 1.2pt `ink` outline, white fill: labelled "hidden split" above, and inside
  "scored once, at the end". Inside it a small padlock shape drawn from a rectangle and an arc.
- One cobalt arrow runs from the bottom right of the dev block into the right block, labelled under it
  "one score, no going back".
- A black (`ink`) bar under both blocks, full width, with white `\scriptsize` text
  "run log: samples, budget, split digest, judge audit" — this is the record that makes the score evidence.

## fig_failure_map (chapter 5)
Five failure modes as five rows, each row a name in `ink` on the left and the signal you would see in a run
log in `inkdim` on the right, joined by a short quiet arrow. Rows, top to bottom (keep the wording):
1. "collapse" → "candidates lose variety between rounds"
2. "reward hacking" → "score rises while the held-out check does not"
3. "judge exploitation" → "judge pass rises, accuracy stays flat"
4. "verifier capture" → "accepts jump where the tests are thin"
5. "repair that will not generalise" → "same failure returns in the next round"
Row separation about 0.36 in; a cobalt left rule down the whole stack; left column right-aligned at 1.55 in,
right column left-aligned at 1.7 in. Make it read as a map, not a table: no boxes, only the rule, the row
arrows and the text.

## fig_finetune_round (chapter 7)
The filter-and-finetune round as a chain of five small boxes across the page:
"sample" → "verify" → "dedupe" → "fine-tune" → "evaluate", each with a one-word sub-label in
`inkdim` underneath: "samples per prompt", "deterministic check", "one copy of each answer",
"weights move", "dev split only". Boxes `panel` with `rule` outline (the `fine-tune` box gets a cobalt
outline because that is where the weights change). A cobalt arrow leads from `evaluate` back under the
whole chain to the first box, labelled "next round". Under the first box put the cost note
"cost: samples x prompts" in `inkdim`.

## fig_grpo_group (chapter 8)
A group of eight samples on a common baseline. Draw eight vertical bars of different heights whose tops are
labelled with the rewards 1, 1, 0, 1, 0, 0, 1, 0; draw the group mean as a dashed cobalt horizontal line
across the bars, labelled "group mean" at the right end. Mark two bars with an arrow up and an arrow down
in `ink`, labelled "advantage +" and "advantage -" respectively. Under the bars put a single line in
`inkdim`: "each reward is scored against its own group, then divided by the group's spread" — but keep
that line short enough to fit 4.3 in; if not, put the note in two lines.

## fig_selfplay_roles (chapter 10)
Three nodes in a triangle: "questioner" (top left), "responder" (top right), "verifier" (bottom centre),
each a `panel` box with `rule` outline, the questioner's box outlined in cobalt. Arrows: questioner →
responder labelled "a question at the target difficulty"; responder → verifier labelled "an answer";
verifier → questioner (the long way, dashed quiet) labelled "right or wrong: the only reward". One extra
cobalt arrow between questioner and responder labelled "novelty gate" (a small diamond on the arrow is fine).

## fig_evolve_archive (chapter 13)
A 4x4 grid of cells, `rule` outlines; four cells filled `panel` and one cell filled cobalt with a white
score inside. A cobalt arrow leaves the grid to a box labelled "parent", then to a box "mutate", then to a
box "evaluate", and a quiet arrow returns from "evaluate" into the grid labelled "best in its cell".
Keep the text tiny but readable at 4.3 in: label the grid "archive: one entry per cell" in `inkdim`.

## fig_harness_revision (chapter 15)
A file on the left ("harness.txt", drawn as a page with five lines), two candidate revisions in the middle
("revision A", "revision B"), each a page with different lines; a small pairwise selector marked with a
`$\times$` and a `$\checkmark$`? — no: use the words "wins" and "loses" — the better one points right to
"keep the better file", and a cobalt arrow loops back to the left underlined "no weight updates". Under the
whole picture one line in `inkdim`: "the difference between two harnesses is decided on the same runs".

Register all seven in `DRAW`. Report which files were written and confirm each PDF exists.
