#!/usr/bin/env python3
"""The verification gate. Applied to the finished PDF, not the build log.

Usage: python3 build/verify.py
"""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "source"
PDF = SRC / "main.pdf"
LOG = SRC / "main.log"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print("[%s] %s%s" % ("ok" if ok else "FAIL", name,
                         ("  " + detail) if detail else ""))


def run(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True,
                              text=True, timeout=900).stdout
    except Exception:
        return ""


log = LOG.read_text(encoding="utf-8", errors="replace") if LOG.exists() else ""
errs = [l for l in log.splitlines()
        if l.startswith("! ") and "Unable to load picture" not in l
        and "Division by 0" not in l]
check("LaTeX errors: 0", not errs, errs[0][:90] if errs else "")
undef = len(re.findall(r"undefined (?:reference|control sequence|citation)", log, re.I))
check("undefined references: 0", undef == 0, str(undef))
over = [m.group(1) for m in re.finditer(r"Overfull \\hbox \(([0-9.]+)pt", log)
        if float(m.group(1)) > 25]
check("overfull hboxes above 25 pt: 0", not over, ",".join(over[:5]))
miss = log.count("Missing character")
check("missing characters: 0", miss == 0, str(miss))
warn = log.count("Warning")
check("LaTeX warnings: 0", warn == 0, str(warn))
info = run("pdfinfo %s" % PDF)
m = re.search(r"^Pages:\s+(\d+)", info, re.M)
pages = int(m.group(1)) if m else 0
check("the PDF has pages", pages > 0, str(pages))
m = re.search(r"^Page size:\s+([0-9.]+) x ([0-9.]+) pts", info, re.M)
if m:
    w, h = float(m.group(1)), float(m.group(2))
    check("trim size 432 x 648 pt", abs(w - 432) < 1 and abs(h - 648) < 1,
          "%.0f x %.0f" % (w, h))
else:
    check("trim size 432 x 648 pt", False, "no page size")
fonts = run("pdffonts %s" % PDF)
lines = [l for l in fonts.splitlines()[2:] if l.strip()]
notemb = [l for l in lines if re.search(r"\bno\b\s+\bno\b", l)]
check("fonts embedded", bool(lines) and not notemb,
      ("%d not embedded" % len(notemb)) if notemb else "%d fonts" % len(lines))
text = run("pdftotext -layout %s -" % PDF)
strays = []
for pat in (r"\\idx\{", r"\\begin\{", r"\\end\{", r"PLACEHOLDER", r"TODO",
            r"\\item", r"\x60\x60\x60"):
    if re.search(pat, text):
        strays.append(pat)
check("stray control sequences in text: none", not strays, ",".join(strays))
check("no unresolved references in text", "??" not in text,
      str(text.count("??")))
failed = [n for n, ok in results if not ok]
print("\n%d checks, %d failed" % (len(results), len(failed)))
sys.exit(1 if failed else 0)
