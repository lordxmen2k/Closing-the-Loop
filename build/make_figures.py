#!/usr/bin/env python3
"""Generate the computed figures into figures/ with matplotlib.

Every number drawn is a number from research/sources.tsv; the row is named in
the caption that the chapter prints, not on the figure.

Usage: python3 build/make_figures.py [name ...]
"""
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIGS = ROOT / "figures"
FONTS = ROOT / "fonts"

for f in ("Cochineal-Roman.otf", "Cochineal-Bold.otf", "Eczar-Medium.otf",
          "InconsolataN-Regular.otf"):
    p = FONTS / f
    if p.exists():
        fm.fontManager.addfont(str(p))

PAPER = "#FBF6EA"
PANEL = "#F3EBD8"
INK = "#1C1B18"
INKDIM = "#5A554A"
ACCENT = "#C63D1F"
QUIET = "#2E5B6B"
RULE = "#D8CDB8"

plt.rcParams.update({
    "font.family": "Cochineal",
    "font.size": 7.6,
    "text.color": INK,
    "axes.edgecolor": RULE,
    "axes.labelcolor": INKDIM,
    "xtick.color": INKDIM,
    "ytick.color": INKDIM,
    "figure.facecolor": PAPER,
    "axes.facecolor": PAPER,
    "savefig.facecolor": PAPER,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def fig_meta_gains():
    labels = ["online RL", "multiple rounds", "single round"]
    vals = [0.63, 0.35, 0.18]
    colors = [QUIET, ACCENT, QUIET]
    fig, ax = plt.subplots(figsize=(4.55, 1.55))
    y = range(len(labels))
    ax.barh(list(y), vals, color=colors, height=0.52)
    ax.errorbar([0.35], [1], xerr=[[0.35 - 0.24], [0.45 - 0.35]],
                fmt="none", ecolor=INK, elinewidth=0.9, capsize=2.5)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels)
    ax.set_xlim(0, 0.8)
    ax.set_xlabel("log-odds shift in the probability of a correct answer")
    for i, v in enumerate(vals):
        xpos = 0.48 if abs(v - 0.35) < 1e-9 else v + 0.02
        ax.text(xpos, i, "%.2f" % v, va="center", fontsize=7.2)
    ax.text(0.35, 1.42, "95% CI 0.24 to 0.45", ha="center", fontsize=6.6,
            color=INKDIM)
    ax.set_ylim(-0.6, 2.65)
    fig.tight_layout(pad=0.2)
    fig.savefig(FIGS / "fig_meta_gains.pdf")
    plt.close(fig)


def fig_judge_decoupling():
    fig, (a, b) = plt.subplots(1, 2, figsize=(4.55, 1.85),
                               gridspec_kw={"width_ratios": [1.25, 1]})
    x = [0, 1]
    a.plot(x, [0.72, 0.94], marker="o", color=ACCENT, lw=1.3, ms=3.5)
    a.plot(x, [0.20, 0.20], marker="s", color=QUIET, lw=1.3, ms=3.5)
    a.text(0.02, 0.97, "judge says pass", color=ACCENT, fontsize=7)
    a.text(0.02, 0.27, "true accuracy", color=QUIET, fontsize=7)
    a.set_xticks(x)
    a.set_xticklabels(["before", "after"])
    a.set_ylim(0, 1.05)
    a.set_xlim(-0.15, 1.15)
    a.set_ylabel("rate")
    a.set_title("the judge moves, accuracy does not", fontsize=7.4, color=INKDIM)
    b.bar([0, 1], [0.719, 0.012], color=[QUIET, ACCENT], width=0.55)
    b.set_xticks([0, 1])
    b.set_xticklabels(["anchored", "de-anchored"])
    b.set_ylim(0, 1.05)
    b.set_title("false positives on known-wrong answers",
                fontsize=7.4, color=INKDIM)
    for i, v in enumerate([0.719, 0.012]):
        b.text(i, v + 0.03, "%.3f" % v, ha="center", fontsize=6.8)
    fig.tight_layout(pad=0.3)
    fig.savefig(FIGS / "fig_judge_decoupling.pdf")
    plt.close(fig)


def fig_hardware_envelope():
    labels = ["Llama 3.1 8B, standard baseline",
              "Llama 3.1 8B, 20K context, 8 gens",
              "model up to 17B",
              "model up to 1.5B"]
    vals = [510.8, 54.33, 15.0, 5.0]
    fig, ax = plt.subplots(figsize=(4.55, 1.65))
    ax.barh(labels, vals, color=[QUIET, ACCENT, QUIET, QUIET], height=0.55)
    ax.set_xscale("log")
    ax.set_xlim(1, 1200)
    ax.set_xlabel("VRAM, GB (log scale)")
    for i, v in enumerate(vals):
        ax.text(v * 1.08, i, ("%g" % v) + " GB", va="center", fontsize=6.8)
    fig.tight_layout(pad=0.25)
    fig.savefig(FIGS / "fig_hardware_envelope.pdf")
    plt.close(fig)


DRAW = {"fig_meta_gains": fig_meta_gains,
        "fig_judge_decoupling": fig_judge_decoupling,
        "fig_hardware_envelope": fig_hardware_envelope}


def main(argv):
    names = argv or sorted(DRAW)
    for n in names:
        if n not in DRAW:
            print("unknown figure: " + n)
            return 1
        DRAW[n]()
        print("make_figures: wrote figures/%s.pdf" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
