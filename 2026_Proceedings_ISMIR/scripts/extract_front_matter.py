"""Cut the front-matter PDF out of the built proceedings.

Keeps everything up to and including the "Papers -- Session 1" divider
(printed page 19), then adds the other session dividers (with their session
chairs), each keeping its printed page number from the full book. Internal
links are dropped (they point to pages that are not in the extract); web
links stay.

Usage (from 2026_Proceedings_ISMIR/):
    python scripts/extract_front_matter.py 2026_Proceedings_ISMIR.pdf \
        Proceedings_2026_FrontMatter.pdf
"""
import re
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, DictionaryObject, NameObject,
                           NumberObject, TextStringObject)

src, out = sys.argv[1], sys.argv[2]
r = PdfReader(src)
labels = r.page_labels
front_end = labels.index('19')          # the Session 1 divider
keep = list(range(front_end + 1))
divs = []
for i in range(front_end + 1, len(r.pages)):
    t = r.pages[i].extract_text() or ''
    if re.match(r'\s*Papers\s*[–-]+\s*Session\s*\d+', t):
        keep.append(i)
        divs.append(i)


def internal(a):
    a = a.get_object()
    return '/Dest' in a or ('/A' in a and a['/A'].get('/S') == '/GoTo')


w = PdfWriter()
for i in keep:
    p = r.pages[i]
    if '/Annots' in p:
        p[NameObject('/Annots')] = ArrayObject([a for a in p['/Annots'] if not internal(a)])
    w.add_page(p)

roman0, arab0 = labels.index('i'), labels.index('1')
nums = ArrayObject([
    NumberObject(0), DictionaryObject({NameObject('/P'): TextStringObject('')}),
    NumberObject(roman0), DictionaryObject({NameObject('/S'): NameObject('/r')}),
    NumberObject(arab0), DictionaryObject({NameObject('/S'): NameObject('/D')})])
for j, i in enumerate(divs):
    nums += [NumberObject(front_end + 1 + j),
             DictionaryObject({NameObject('/S'): NameObject('/D'),
                               NameObject('/St'): NumberObject(int(labels[i]))})]
w._root_object[NameObject('/PageLabels')] = DictionaryObject({NameObject('/Nums'): nums})
w.compress_identical_objects(remove_identicals=True, remove_orphans=True)
w.write(out)
print(len(keep), 'pages; dividers at', [labels[i] for i in divs])
