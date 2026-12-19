#!/usr/bin/env python3
"""Generate the typeset code listings from code/.

Every listing is a slice of a file in code/ named in research/listings.tsv.
Nothing in a listing is typed by hand: the manifest gives the file and the
line numbers, this script reads those lines and writes
source/listings/<key>.tex, which the chapters include with \listing{<key>}.

Usage: python3 build/gen_listings.py
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CODE = ROOT / "code"
TSV = ROOT / "research" / "listings.tsv"
OUT = ROOT / "source" / "listings"
FIELDS = ["key", "path", "first", "last", "note"]


def load_manifest():
    lines = [l for l in TSV.read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.startswith("#")]
    header = lines[0].split("|")
    if header != FIELDS:
        sys.exit("research/listings.tsv: header is not " + "|".join(FIELDS))
    rows, seen = [], set()
    for n, line in enumerate(lines[1:], start=2):
        parts = line.split("|")
        if len(parts) != len(FIELDS):
            sys.exit("listings.tsv:%d has %d fields, want %d" % (n, len(parts), len(FIELDS)))
        row = dict(zip(FIELDS, (p.strip() for p in parts)))
        if row["key"] in seen:
            sys.exit("listings.tsv: duplicate key " + row["key"])
        seen.add(row["key"])
        try:
            row["first"] = int(row["first"])
            row["last"] = int(row["last"])
        except ValueError:
            sys.exit("listings.tsv: %s: first and last must be numbers" % row["key"])
        rows.append(row)
    return rows


def read_slice(row):
    src = CODE / row["path"]
    if not src.exists():
        sys.exit("listings.tsv: %s: no file code/%s" % (row["key"], row["path"]))
    lines = src.read_text(encoding="utf-8").splitlines()
    if not (1 <= row["first"] <= row["last"] <= len(lines)):
        sys.exit("listings.tsv: %s: lines %d-%d outside code/%s (%d lines)"
                 % (row["key"], row["first"], row["last"], row["path"], len(lines)))
    return lines[row["first"] - 1:row["last"]]


def render(row, body):
    head = ("\\begin{listingpanel}{\\code{code/%s}\\,\\textperiodcentered\\,lines %d--%d}"
            % (row["path"], row["first"], row["last"]))
    return "\n".join([
        head,
        "\\begin{Verbatim}[numbers=left, firstnumber=%d, numbersep=6pt," % row["first"],
        "  xleftmargin=2.1em, fontsize=\\fontsize{7.3}{9.0}\\selectfont,",
        "  breaklines, breakanywhere, breaksymbolleft={}]",
        *body,
        "\\end{Verbatim}",
        "\\end{listingpanel}",
        ""])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = load_manifest()
    for row in rows:
        (OUT / (row["key"] + ".tex")).write_text(
            render(row, read_slice(row)), encoding="utf-8")
    print("gen_listings: wrote %d listings" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
