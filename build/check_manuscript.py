#!/usr/bin/env python3
"""The manuscript gate.

Checks every chapter against the contract in research/HOUSE_STYLE.md:
title, label, lead paragraph, at least one listing, a box, four to six
exercises with a solution each, three index entries, a citation, no
placeholder. Then checks the citation numbers against research/sources.tsv
and the overall prose budget.

Usage: python3 build/check_manuscript.py [--draft]
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "source"
CH = SRC / "chapters"
SOL = SRC / "solutions"
TSV = ROOT / "research" / "sources.tsv"
LIST = ROOT / "research" / "listings.tsv"
N_CHAPTERS = 22
WORD_FLOOR = 40000

BANNED = ["PLACEHOLDER", "TODO", "Mavis", "MiniMax"]


def strip_listings(text):
    text = re.sub(r"\\begin\{listingpanel\}.*?\\end\{listingpanel\}", " ", text, flags=re.S)
    text = re.sub(r"\\begin\{Verbatim\}.*?\\end\{Verbatim\}", " ", text, flags=re.S)
    return text


def prose_words(text):
    t = strip_listings(text)
    t = re.sub(r"\\(begin|end)\{[^}]*\}(\[[^\]]*\])?", " ", t)
    t = re.sub(r"\\[a-zA-Z@]+\*?(\[[^\]]*\])?", " ", t)
    t = re.sub(r"[{}$^_&~\\]", " ", t)
    return len([w for w in t.split() if re.search(r"[A-Za-z0-9]", w)])


def main(argv):
    draft = "--draft" in argv
    fails, notes = [], []

    src_nums = set()
    for line in TSV.read_text(encoding="utf-8").splitlines()[1:]:
        if line.strip():
            src_nums.add(int(line.split("\t")[0]))
    listing_keys = set()
    for line in LIST.read_text(encoding="utf-8").splitlines()[1:]:
        if line.strip():
            listing_keys.add(line.split("|")[0])

    cited, total_words = set(), 0
    ex_labels = []
    missing = []
    for n in range(1, N_CHAPTERS + 1):
        ch = "ch%02d" % n
        f = CH / (ch + ".tex")
        if not f.exists():
            missing.append(ch)
            continue
        text = f.read_text(encoding="utf-8")
        body = strip_listings(text)
        if not re.search(r"\\chapter\{", text):
            fails.append("%s: no \\chapter{}" % ch)
        if not re.search(r"\\label\{ch:%02d\}" % n, text):
            fails.append("%s: no \\label{ch:%02d}" % (ch, n))
        if "\\chapterlead{" not in text:
            fails.append("%s: no \\chapterlead" % ch)
        keys = re.findall(r"\\listing\{([^}]+)\}", text)
        if not keys:
            fails.append("%s: no \\listing{}" % ch)
        for k in keys:
            if k not in listing_keys:
                fails.append("%s: listing key not in manifest: %s" % (ch, k))
        if not ("\\begin{takeaway}" in text or "\\begin{pitfall}" in text):
            fails.append("%s: no takeaway or pitfall box" % ch)
        labels = re.findall(r"\\exercise\{([^}]+)\}", body)
        if not (4 <= len(labels) <= 6):
            fails.append("%s: %d exercises (want 4 to 6)" % (ch, len(labels)))
        ex_labels += labels
        idx = len(re.findall(r"\\idx\{", body))
        if idx < 3:
            fails.append("%s: %d index entries (want at least 3)" % (ch, idx))
        cites = [int(x) for x in re.findall(r"\[(\d+)\]", body)]
        if not cites:
            fails.append("%s: no citation [n]" % ch)
        for c in cites:
            if c not in src_nums:
                fails.append("%s: citation [%d] not in sources.tsv" % (ch, c))
            cited.add(c)
        for b in BANNED:
            if b in text:
                fails.append("%s: banned string %r" % (ch, b))
        total_words += prose_words(text)
        sol = SOL / (ch + ".tex")
        if not sol.exists():
            fails.append("%s: no solution file" % ch)
        else:
            s = sol.read_text(encoding="utf-8")
            for lab in labels:
                if ("\\solution{%s}" % lab) not in s:
                    fails.append("%s: no solution for %s" % (ch, lab))

    for lab in sorted(set(ex_labels)):
        if ex_labels.count(lab) > 1:
            fails.append("duplicate exercise label: %s" % lab)

    if missing and not draft:
        fails.append("missing chapters: " + ", ".join(missing))
    elif missing:
        notes.append("draft: missing chapters " + ", ".join(missing))

    uncited = sorted(src_nums - cited)
    if uncited:
        notes.append("sources not cited in the chapters: " + ", ".join(map(str, uncited)))
    if total_words < WORD_FLOOR and not draft:
        fails.append("prose budget: %d words, floor %d" % (total_words, WORD_FLOOR))
    else:
        notes.append("prose words in chapters: %d" % total_words)

    for nline in notes:
        print("note: " + nline)
    if fails:
        print("manuscript gate FAILED")
        for f in fails[:40]:
            print("  " + f)
        return 1
    print("manuscript gate PASSED: %d chapters, %d citations, %d words"
          % (N_CHAPTERS - len(missing), len(cited), total_words))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
