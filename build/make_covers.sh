#!/bin/sh
# Build the front and back covers into figures/.
# Usage: ./build/make_covers.sh
set +e
cd "$(dirname "$0")/.."
for name in cover_front cover_back; do
  ( cd source && xelatex -interaction=nonstopmode -halt-on-error "$name.tex" >/dev/null \
    && xelatex -interaction=nonstopmode -halt-on-error "$name.tex" >/dev/null ) || {
    echo "FAILED: $name"; exit 1; }
  cp "source/$name.pdf" "figures/$name.pdf"
  pdftoppm -png -r 300 -singlefile "figures/$name.pdf" "figures/$name"
  echo "wrote figures/$name.pdf and figures/$name.png"
done
