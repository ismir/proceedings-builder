#!/bin/bash -xue

echo cleaning up...
rm -f 2026_Proceedings_ISMIR.{aux,ain,log,out,toc}

echo initial pdflatex...
pdflatex 2026_Proceedings_ISMIR.tex

echo perl script to generate authorindex...
perl authorindex.pl 2026_Proceedings_ISMIR.aux

echo final pdflatex...
# running twice is safer
pdflatex 2026_Proceedings_ISMIR.tex
pdflatex 2026_Proceedings_ISMIR.tex

echo restore the camera-readies\' hyperlinks \(pdfpages drops them\)...
"${PYTHON:-python3}" scripts/add_paper_links.py 2026_Proceedings_ISMIR.pdf
