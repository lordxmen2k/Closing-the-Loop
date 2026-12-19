#!/usr/bin/env python3
"""Gate one chapter by number: python3 build/check_chapter.py 3"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import check_manuscript as cm  # noqa: E402


def main(argv):
    if len(argv) != 1 or not argv[0].isdigit():
        print("usage: check_chapter.py NN")
        return 2
    n = int(argv[0])
    f = cm.CH / ("ch%02d.tex" % n)
    if not f.exists():
        print("no such chapter: %s" % f)
        return 1
    text = f.read_text(encoding="utf-8")
    fails = []
    if not re.search(r"\\chapter\{", text):
        fails.append("no \\chapter{}")
    if not re.search(r"\\label\{ch:%02d\}" % n, text):
        fails.append("no \\label{ch:%02d}" % n)
    if "\\chapterlead{" not in text:
        fails.append("no \\chapterlead")
    if not re.findall(r"\\listing\{([^}]+)\}", text):
        fails.append("no \\listing{}")
    if not ("\\begin{takeaway}" in text or "\\begin{pitfall}" in text):
        fails.append("no box")
    labels = re.findall(r"\\exercise\{([^}]+)\}", text)
    if not (4 <= len(labels) <= 6):
        fails.append("%d exercises" % len(labels))
    if len(re.findall(r"\\idx\{", text)) < 3:
        fails.append("fewer than 3 index entries")
    if not re.findall(r"\[(\d+)\]", text):
        fails.append("no citation")
    print("ch%02d: %d words; " % (n, cm.prose_words(text)) +
          ("PASS" if not fails else "FAIL: " + "; ".join(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
