#!/usr/bin/env python3
"""Generate the schematic figures with TikZ standalone into figures/.

Usage: python3 build/make_diagrams.py [name ...]
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIGS = ROOT / "figures"
BUILD = ROOT / "build"

PRE = r"""\documentclass[border=5pt]{standalone}
\usepackage{fontspec}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,positioning,calc}
\definecolor{paper}{HTML}{FFFFFF}
\definecolor{panel}{HTML}{EEF2FB}
\definecolor{ink}{HTML}{0E1014}
\definecolor{inkdim}{HTML}{5B6169}
\definecolor{accent}{HTML}{0D2BD6}
\definecolor{quiet}{HTML}{0E1014}
\definecolor{rule}{HTML}{C8CEDA}
\setmainfont{IBM Plex Sans Condensed}[Path=../fonts/,Extension=.ttf,UprightFont=IBMPlexSansCondensed-SemiBold,BoldFont=IBMPlexSansCondensed-Bold]
\begin{document}
"""

POST = r"""\end{document}"""


def fig_loop_stages():
    return r"""\begin{tikzpicture}[x=1in,y=1in,
      box/.style={draw=rule,fill=panel,rounded corners=2pt,line width=0.6pt,
        minimum width=0.92in,minimum height=0.54in,align=center,
        font=\small,text=ink},
      ar/.style={-{Stealth[length=2.4mm,width=1.6mm]},draw=accent,line width=0.9pt},
      qr/.style={-{Stealth[length=2mm,width=1.4mm]},draw=quiet,line width=0.7pt}]
    \node[box] (a) at (0.66,1.00) {Acquire\\[-1pt]{\scriptsize\color{inkdim}sample}};
    \node[box] (b) at (1.80,1.00) {Select\\[-1pt]{\scriptsize\color{inkdim}score}};
    \node[box] (c) at (2.94,1.00) {Optimise\\[-1pt]{\scriptsize\color{inkdim}update}};
    \node[box] (d) at (4.08,1.00) {Refine\\[-1pt]{\scriptsize\color{inkdim}revise}};
    \draw[ar] (a) -- (b);
    \draw[ar] (b) -- (c);
    \draw[ar] (c) -- (d);
    \foreach \n in {a,b,c,d} {\draw[qr] (\n.south) -- ++(0,-0.22);}
    \draw[quiet,line width=0.7pt] (0.66,0.46) -- (4.08,0.46);
    \node[font=\scriptsize,text=quiet,anchor=north] at (2.37,0.36)
      {evaluation on every stage: one sealed split, scored once};
    \draw[qr] (4.08,0.46) -- (4.08,0.18) -- (0.66,0.18) -- (0.66,0.46);
    \node[font=\scriptsize,text=quiet,anchor=north] at (2.37,0.12)
      {the next round starts from what the last one scored};
  \end{tikzpicture}"""


def fig_harness_split():
    return r"""\begin{tikzpicture}[x=1in,y=1in,
      ar/.style={-{Stealth[length=2.4mm,width=1.6mm]},draw=accent,line width=0.9pt}]
    \draw[draw=rule,fill=panel,line width=0.6pt] (0,1.15) rectangle (2.15,2.10);
    \draw[draw=ink,fill=white,line width=1.2pt] (2.40,1.15) rectangle (4.15,2.10);
    \node[font=\footnotesize,text=ink,anchor=south] at (1.075,2.19) {dev split};
    \node[font=\footnotesize,text=ink,anchor=south] at (3.275,2.19) {hidden split};
    \node[font=\scriptsize,text=inkdim] at (1.075,1.91) {the loop may see it: many passes};
    \draw[ar] (1.2441,1.4816) arc (20:340:0.18);
    \node[font=\scriptsize,text=inkdim] at (3.275,1.91) {scored once, at the end};
    \draw[ink,line width=0.9pt] (3.215,1.48) arc (180:0:0.06);
    \draw[ink,line width=0.9pt,fill=white] (3.155,1.28) rectangle (3.395,1.48);
    \draw[ar] (1.85,1.15) -- (1.85,0.93) -- (2.48,0.93) -- (2.48,1.15);
    \node[font=\scriptsize,text=inkdim,anchor=north] at (2.165,0.87) {one score, no going back};
    \fill[ink] (0,0.28) rectangle (4.15,0.58);
    \node[font=\scriptsize,text=white] at (2.075,0.43) {run log: samples, budget, split digest, judge audit};
  \end{tikzpicture}"""


def fig_failure_map():
    rows = [
        ("collapse", "candidates lose variety between rounds"),
        ("reward hacking", "score rises while the held-out check does not"),
        ("judge exploitation", "judge pass rises, accuracy stays flat"),
        ("verifier capture", "accepts jump where the tests are thin"),
        ("repair that will not generalise", "same failure returns in the next round"),
    ]
    out = [r"""\begin{tikzpicture}[x=1in,y=1in,
      qr/.style={-{Stealth[length=1.6mm,width=1.1mm]},draw=quiet,line width=0.7pt}]
    \draw[accent,line width=1.3pt] (0,0.06) -- (0,1.70);"""]
    for i, (left, right) in enumerate(rows):
        y = 1.60 - i * 0.36
        out.append(r"    \node[font=\footnotesize,text=ink,anchor=east] at (1.55,%.2f) {%s};" % (y, left))
        out.append(r"    \node[font=\footnotesize,text=inkdim,anchor=west] at (1.70,%.2f) {%s};" % (y, right))
        out.append(r"    \draw[qr] (1.55,%.2f) -- (1.68,%.2f);" % (y, y))
    out.append(r"  \end{tikzpicture}")
    return "\n".join(out)


def fig_finetune_round():
    items = [
        ("sample", r"samples per\\prompt"),
        ("verify", r"deterministic\\check"),
        ("dedupe", r"one copy of\\each answer"),
        ("fine-tune", "weights move"),
        ("evaluate", "dev split only"),
    ]
    out = [r"""\begin{tikzpicture}[x=1in,y=1in,
      ar/.style={-{Stealth[length=2.2mm,width=1.5mm]},draw=accent,line width=0.9pt}]"""]
    centers = []
    for i, (name, sub) in enumerate(items):
        cx = 0.33 + i * 0.85
        centers.append(cx)
        if name == "fine-tune":
            out.append(r"  \draw[draw=accent,fill=panel,line width=0.9pt,rounded corners=2pt] (%.2f,1.20) rectangle (%.2f,1.82);" % (cx - 0.33, cx + 0.33))
        else:
            out.append(r"  \draw[draw=rule,fill=panel,line width=0.6pt,rounded corners=2pt] (%.2f,1.20) rectangle (%.2f,1.82);" % (cx - 0.33, cx + 0.33))
        out.append(r"  \node[font=\footnotesize,text=ink] at (%.2f,1.66) {%s};" % (cx, name))
        out.append(r"  \node[font=\scriptsize,text=inkdim,align=center] at (%.2f,1.40) {%s};" % (cx, sub))
    for i in range(4):
        x0 = centers[i] + 0.33
        x1 = centers[i + 1] - 0.33
        out.append(r"  \draw[ar] (%.2f,1.51) -- (%.2f,1.51);" % (x0, x1))
    out.append(r"  \draw[ar] (3.73,1.20) -- (3.73,0.95) -- (0.33,0.95) -- (0.33,1.20);")
    out.append(r"  \node[font=\scriptsize,text=inkdim,anchor=north] at (2.03,0.89) {next round};")
    out.append(r"  \node[font=\scriptsize,text=inkdim,anchor=west] at (0,0.62) {cost: samples x prompts};")
    out.append(r"  \end{tikzpicture}")
    return "\n".join(out)


def fig_grpo_group():
    rewards = ["1", "1", "0", "1", "0", "0", "1", "0"]
    heights = [0.52, 0.58, 0.16, 0.50, 0.13, 0.12, 0.56, 0.18]
    base = 0.90
    out = [r"""\begin{tikzpicture}[x=1in,y=1in]"""]
    for i, (rw, h) in enumerate(zip(rewards, heights)):
        cx = 0.13 + 0.40 * i
        out.append(r"  \draw[draw=rule,fill=panel,line width=0.6pt] (%.2f,%.2f) rectangle (%.2f,%.2f);" % (cx - 0.13, base, cx + 0.13, base + h))
        out.append(r"  \node[font=\scriptsize,text=ink,anchor=south] at (%.2f,%.2f) {%s};" % (cx, base + h + 0.06, rw))
    out.append(r"  \draw[accent,dashed,line width=0.8pt] (-0.04,1.34) -- (3.12,1.34);")
    out.append(r"  \node[font=\scriptsize,text=inkdim,anchor=west] at (3.18,1.34) {group mean};")
    out.append(r"  \draw[ink,-{Stealth[length=2.0mm,width=1.4mm]},line width=0.8pt] (0.53,1.72) -- (0.53,2.00);")
    out.append(r"  \node[font=\scriptsize,text=inkdim,anchor=west] at (0.65,1.86) {advantage +};")
    out.append(r"  \draw[ink,-{Stealth[length=2.0mm,width=1.4mm]},line width=0.8pt] (2.13,1.72) -- (2.13,1.44);")
    out.append(r"  \node[font=\scriptsize,text=inkdim,anchor=east] at (2.01,1.58) {advantage -};")
    out.append(r"  \node[font=\scriptsize,text=inkdim,align=center,anchor=north] at (1.53,0.80) {each reward is scored against its own group, then divided by the group's spread};")
    out.append(r"  \end{tikzpicture}")
    return "\n".join(out)


def fig_selfplay_roles():
    return r"""\begin{tikzpicture}[x=1in,y=1in,
      ar/.style={-{Stealth[length=2.4mm,width=1.6mm]},draw=accent,line width=0.9pt},
      qr/.style={-{Stealth[length=2mm,width=1.4mm]},draw=quiet,line width=0.7pt}]
    \draw[draw=accent,fill=panel,line width=0.9pt,rounded corners=2pt] (0.325,1.48) rectangle (1.375,1.92);
    \draw[draw=rule,fill=panel,line width=0.6pt,rounded corners=2pt] (2.575,1.48) rectangle (3.625,1.92);
    \draw[draw=rule,fill=panel,line width=0.6pt,rounded corners=2pt] (1.45,0.28) rectangle (2.50,0.72);
    \node[font=\footnotesize,text=ink] at (0.85,1.70) {questioner};
    \node[font=\footnotesize,text=ink] at (3.10,1.70) {responder};
    \node[font=\footnotesize,text=ink] at (1.975,0.50) {verifier};
    \draw[ar] (1.375,1.70) -- (2.575,1.70);
    \node[font=\scriptsize,text=inkdim,anchor=south] at (1.975,1.98) {a question at the target difficulty};
    \draw[ar] (1.375,1.56) .. controls (1.70,1.32) and (2.25,1.32) .. (2.575,1.56);
    \fill[accent] (1.975,1.43) -- (2.01,1.38) -- (1.975,1.33) -- (1.94,1.38) -- cycle;
    \node[font=\scriptsize,text=inkdim,anchor=north] at (1.975,1.27) {novelty gate};
    \draw[ar] (2.85,1.48) -- (2.28,0.72);
    \node[font=\scriptsize,text=inkdim,anchor=west] at (2.66,1.10) {an answer};
    \draw[qr,dashed] (1.45,0.50) -- (0.12,0.50) -- (0.12,1.70) -- (0.325,1.70);
    \node[font=\scriptsize,text=inkdim,align=center,anchor=north] at (0.80,0.42) {right or wrong:\\the only reward};
  \end{tikzpicture}"""


def fig_evolve_archive():
    out = [r"""\begin{tikzpicture}[x=1in,y=1in,
      ar/.style={-{Stealth[length=2.2mm,width=1.5mm]},draw=accent,line width=0.9pt},
      qr/.style={-{Stealth[length=2mm,width=1.4mm]},draw=quiet,line width=0.7pt}]"""]
    cell = 0.26
    x0, y0 = 0.0, 0.30
    panel_cells = {(1, 3), (2, 1), (2, 3), (3, 4)}
    for r in range(1, 5):
        for c in range(1, 5):
            xa = x0 + (c - 1) * cell
            ya = y0 + (r - 1) * cell
            if (c, r) == (4, 4):
                out.append(r"  \draw[draw=rule,fill=accent,line width=0.6pt] (%.2f,%.2f) rectangle (%.2f,%.2f);" % (xa, ya, xa + cell, ya + cell))
                out.append(r"  \node[font=\scriptsize,text=white] at (%.2f,%.2f) {0.9};" % (xa + cell / 2, ya + cell / 2))
            elif (c, r) in panel_cells:
                out.append(r"  \draw[draw=rule,fill=panel,line width=0.6pt] (%.2f,%.2f) rectangle (%.2f,%.2f);" % (xa, ya, xa + cell, ya + cell))
            else:
                out.append(r"  \draw[draw=rule,fill=white,line width=0.6pt] (%.2f,%.2f) rectangle (%.2f,%.2f);" % (xa, ya, xa + cell, ya + cell))
    out.append(r"  \node[font=\scriptsize,text=inkdim,anchor=south] at (0.52,1.40) {archive: one entry per cell};")
    for cx, label, w in [(1.55, "parent", 0.60), (2.35, "mutate", 0.60), (3.15, "evaluate", 0.62)]:
        out.append(r"  \draw[draw=rule,fill=panel,line width=0.6pt,rounded corners=2pt] (%.2f,0.65) rectangle (%.2f,0.99);" % (cx - w / 2, cx + w / 2))
        out.append(r"  \node[font=\footnotesize,text=ink] at (%.2f,0.82) {%s};" % (cx, label))
    out.append(r"  \draw[ar] (1.04,0.82) -- (1.25,0.82);")
    out.append(r"  \draw[ar] (1.85,0.82) -- (2.05,0.82);")
    out.append(r"  \draw[ar] (2.65,0.82) -- (2.84,0.82);")
    out.append(r"  \draw[qr] (3.15,0.65) -- (3.15,0.12) -- (0.52,0.12) -- (0.52,0.30);")
    out.append(r"  \node[font=\scriptsize,text=inkdim,anchor=south] at (1.80,0.17) {best in its cell};")
    out.append(r"  \end{tikzpicture}")
    return "\n".join(out)


def fig_harness_revision():
    return r"""\begin{tikzpicture}[x=1in,y=1in,
      ar/.style={-{Stealth[length=2.2mm,width=1.5mm]},draw=accent,line width=0.9pt},
      qr/.style={-{Stealth[length=2mm,width=1.4mm]},draw=quiet,line width=0.7pt}]
    \draw[draw=rule,fill=white,line width=0.8pt] (0.02,1.30) rectangle (0.64,2.02);
    \node[font=\scriptsize,text=ink,anchor=south] at (0.33,2.08) {harness.txt};
    \foreach \y/\xe in {1.90/0.55,1.78/0.45,1.66/0.53,1.54/0.38,1.42/0.50}
      {\draw[draw=inkdim,line width=0.5pt] (0.11,\y) -- (\xe,\y);}
    \draw[draw=rule,fill=white,line width=0.8pt] (1.00,1.42) rectangle (1.56,2.02);
    \node[font=\scriptsize,text=ink,anchor=south] at (1.28,2.08) {revision A};
    \foreach \y/\xe in {1.90/1.47,1.78/1.35,1.66/1.45,1.54/1.28}
      {\draw[draw=inkdim,line width=0.5pt] (1.09,\y) -- (\xe,\y);}
    \draw[draw=rule,fill=white,line width=0.8pt] (1.00,0.52) rectangle (1.56,1.12);
    \node[font=\scriptsize,text=ink,anchor=south] at (1.28,1.18) {revision B};
    \foreach \y/\xe in {1.00/1.48,0.88/1.30,0.76/1.44,0.64/1.20}
      {\draw[draw=inkdim,line width=0.5pt] (1.09,\y) -- (\xe,\y);}
    \draw[qr] (0.64,1.66) -- (0.82,1.66);
    \draw[qr] (0.82,1.66) -- (0.82,1.72) -- (1.00,1.72);
    \draw[qr] (0.82,1.66) -- (0.82,0.82) -- (1.00,0.82);
    \draw[draw=ink,fill=white,line width=0.8pt] (1.80,1.00) rectangle (2.30,1.44);
    \draw[draw=rule,line width=0.6pt] (1.80,1.22) -- (2.30,1.22);
    \node[font=\scriptsize,text=accent] at (2.05,1.33) {wins};
    \node[font=\scriptsize,text=inkdim] at (2.05,1.11) {loses};
    \draw[ar] (1.56,1.72) -- (1.80,1.33);
    \draw[qr] (1.56,0.82) -- (1.80,1.11);
    \draw[draw=rule,fill=panel,line width=0.6pt,rounded corners=2pt] (2.50,1.11) rectangle (3.55,1.55);
    \node[font=\footnotesize,text=ink] at (3.025,1.33) {keep the better file};
    \draw[ar] (2.30,1.33) -- (2.50,1.33);
    \draw[ar] (3.025,1.11) -- (3.025,0.30) -- (0.33,0.30) -- (0.33,1.30);
    \node[font=\scriptsize,text=inkdim,anchor=south] at (1.70,0.32) {no weight updates};
    \node[font=\scriptsize,text=inkdim,align=center,anchor=north] at (1.80,0.13) {the difference between two harnesses is decided on the same runs};
  \end{tikzpicture}"""


DRAW = {
    "fig_loop_stages": fig_loop_stages,
    "fig_harness_split": fig_harness_split,
    "fig_failure_map": fig_failure_map,
    "fig_finetune_round": fig_finetune_round,
    "fig_grpo_group": fig_grpo_group,
    "fig_selfplay_roles": fig_selfplay_roles,
    "fig_evolve_archive": fig_evolve_archive,
    "fig_harness_revision": fig_harness_revision,
}


def build_one(name):
    tex = BUILD / ("_fig_" + name + ".tex")
    tex.write_text(PRE + DRAW[name]() + POST, encoding="utf-8")
    r = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error",
                        tex.name], cwd=BUILD, capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        print("make_diagrams: %s FAILED" % name)
        print(r.stdout[-1500:])
        return False
    (BUILD / ("_fig_" + name + ".pdf")).replace(FIGS / (name + ".pdf"))
    print("make_diagrams: wrote figures/%s.pdf" % name)
    return True


def main(argv):
    names = argv or sorted(DRAW)
    ok = True
    for n in names:
        if n not in DRAW:
            print("unknown figure: " + n)
            ok = False
            continue
        ok = build_one(n) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
