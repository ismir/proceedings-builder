#!/bin/sh
# Builds snippets.pdf (one Arabic word per page) and splits it into the
# single-page files the proceedings include.
set -e
cd "$(dirname "$0")"
lualatex -interaction=nonstopmode snippets.tex >/dev/null
gs -q -dNOPAUSE -dBATCH -sDEVICE=pdfwrite -dFirstPage=1 -dLastPage=1 -sOutputFile=athar.pdf snippets.pdf
gs -q -dNOPAUSE -dBATCH -sDEVICE=pdfwrite -dFirstPage=2 -dLastPage=2 -sOutputFile=athar-bold.pdf snippets.pdf
gs -q -dNOPAUSE -dBATCH -sDEVICE=pdfwrite -dFirstPage=3 -dLastPage=3 -sOutputFile=majlis.pdf snippets.pdf
rm -f snippets.aux snippets.log
