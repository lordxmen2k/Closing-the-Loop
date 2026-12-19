#!/bin/sh
# Build "Closing the Loop" to PDF.
# Usage: ./build.sh [--no-gate]
set +e
cd "$(dirname "$0")"
GATE=1
if [ "$1" = "--no-gate" ]; then GATE=0; fi

# 1. generated inputs
python3 build/gen_listings.py || echo "WARNING: gen_listings failed"
python3 build/gen_sources.py || echo "WARNING: gen_sources failed"

if [ "$GATE" = 1 ]; then
  python3 build/check_listings.py || { echo "ERROR: listing check failed"; exit 1; }
  python3 build/check_manuscript.py || { echo "ERROR: manuscript gate failed"; exit 1; }
fi

# 2. word count from the book's own source (listings excluded)
python3 - <<'PY'
import re, pathlib
src = pathlib.Path("source")
files = sorted(src.glob("chapters/*.tex")) + [src / "frontmatter.tex", src / "backmatter.tex"]
words = 0
for f in files:
    t = f.read_text(encoding="utf-8")
    t = re.sub(r"\\begin\{listingpanel\}.*?\\end\{listingpanel\}", " ", t, flags=re.S)
    t = re.sub(r"\\begin\{Verbatim\}.*?\\end\{Verbatim\}", " ", t, flags=re.S)
    t = re.sub(r"\\(begin|end)\{[^}]*\}(\[[^\]]*\])?", " ", t)
    t = re.sub(r"\\[a-zA-Z@]+\*?(\[[^\]]*\])?", " ", t)
    t = re.sub(r"[{}$^_&~\\]", " ", t)
    words += len([w for w in t.split() if re.search(r"[A-Za-z0-9]", w)])
pathlib.Path("source/generated.tex").write_text(
    "\\newcommand{\\bookPages}{000}\n\\newcommand{\\bookWords}{%s}\n" % format(words, ","),
    encoding="utf-8")
pathlib.Path("source/.wordcount").write_text(str(words), encoding="utf-8")
print("prose word count:", words)
PY

# 3. figures
python3 build/make_diagrams.py || echo "WARNING: make_diagrams failed"
python3 build/make_figures.py || echo "WARNING: make_figures failed"

# 4. typeset
SOURCE_DATE_EPOCH=1797687600
FORCE_SOURCE_DATE=1
export SOURCE_DATE_EPOCH FORCE_SOURCE_DATE
cd source
xelatex -file-line-error -interaction=nonstopmode main.tex >/dev/null || true
xelatex -file-line-error -interaction=nonstopmode main.tex >/dev/null
[ -f main.aux ] && makeindex -q main.idx 2>/dev/null || true
xelatex -file-line-error -interaction=nonstopmode main.tex >/dev/null
xelatex -file-line-error -interaction=nonstopmode main.tex >/dev/null

# 5. page count, then refresh the colophon until it settles
WORDS=$(cat .wordcount)
COVERS=0
if [ -f ../figures/cover_front.pdf ] && [ -f ../figures/cover_back.pdf ]; then COVERS=2; fi
PAGES=""
for attempt in 1 2 3 4 5; do
  TOTAL=$(pdfinfo main.pdf | awk '/^Pages:/{print $2}')
  WANT=$((TOTAL - COVERS))
  if [ "$PAGES" = "$WANT" ]; then break; fi
  PAGES=$WANT
  python3 - "$PAGES" "$WORDS" <<'PY'
import sys, pathlib
pathlib.Path("generated.tex").write_text(
    "\\newcommand{\\bookPages}{%s}\n\\newcommand{\\bookWords}{%s}\n" % (sys.argv[1], sys.argv[2]),
    encoding="utf-8")
PY
  xelatex -interaction=nonstopmode main.tex >/dev/null
  xelatex -interaction=nonstopmode main.tex >/dev/null
done
TOTAL=$(pdfinfo main.pdf | awk '/^Pages:/{print $2}')
FINAL=$((TOTAL - COVERS))
if [ "$FINAL" != "$PAGES" ]; then
  echo "ERROR: page count did not settle (colophon says $PAGES, book has $FINAL)"
  exit 1
fi
cd ..
cp source/main.pdf output/Closing-the-Loop.pdf
echo "PAGES=$PAGES (of $TOTAL including covers)  WORDS=$WORDS"
