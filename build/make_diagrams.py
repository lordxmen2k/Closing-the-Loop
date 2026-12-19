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


DRAW = {"fig_loop_stages": fig_loop_stages}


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
