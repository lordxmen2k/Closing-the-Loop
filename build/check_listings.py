#!/usr/bin/env python3
"""Check every generated listing against the slice of code/ it names.

Fails if a generated file is missing, differs from what the generator would
write now (the code moved under it), or is left over from a removed row.

Usage: python3 build/check_listings.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gen_listings  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "source" / "listings"


def main():
    rows = gen_listings.load_manifest()
    fails = []
    for row in rows:
        gen = OUT / (row["key"] + ".tex")
        if not gen.exists():
            fails.append("%s: not generated" % row["key"])
            continue
        want = gen_listings.render(row, gen_listings.read_slice(row))
        have = gen.read_text(encoding="utf-8")
        if want != have:
            fails.append("%s: generated listing differs from code/%s lines %d-%d"
                         % (row["key"], row["path"], row["first"], row["last"]))
    known = {r["key"] for r in rows}
    extra = sorted(p.stem for p in OUT.glob("*.tex") if p.stem not in known)
    if extra:
        fails.append("generated but not in the manifest: " + ", ".join(extra))
    if fails:
        print("listing check FAILED")
        for f in fails[:20]:
            print("  " + f)
        return 1
    print("listings: %d slices match code/" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
