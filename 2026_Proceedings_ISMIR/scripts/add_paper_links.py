"""Restore the camera-readies' hyperlinks in the built proceedings.

\\includepdf (pdfpages) places each paper page as an image of the page, and
drops its link annotations. PDF viewers then guess URLs from the text, and
a URL wrapped over two lines becomes a broken link (paper 206's repository
link, reported 2026-11-17). This script copies every link annotation of
each camera-ready onto the matching proceedings page:

  * web links (/URI) as they are;
  * links inside the paper (citations, footnotes, figures, sections) to the
    same spot of the same paper in the proceedings.

Each paper page's position on the proceedings page (the pdfpages offset and
scale) is read from the proceedings page itself, so the link areas line up
exactly. Papers are matched to their pages through the .toc file.

Usage (run from 2026_Proceedings_ISMIR/, after the final pdflatex):
    python scripts/add_paper_links.py 2026_Proceedings_ISMIR.pdf
The PDF is rewritten in place.
"""
import os
import re
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, ContentStream, DictionaryObject,
                           FloatObject, NameObject, NullObject, NumberObject,
                           TextStringObject)

PROC = sys.argv[1] if len(sys.argv) > 1 else '2026_Proceedings_ISMIR.pdf'
TOC = os.path.splitext(PROC)[0] + '.toc'
PAPERS_TEX = 'papers.tex'


def mul(a, b):
    """Matrix product a*b for PDF 6-element matrices (apply a, then b)."""
    return [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]]


def placement(page, reader):
    """The matrix that maps the included paper page onto this page."""
    xobjs = page['/Resources'].get('/XObject', {})
    ctm, stack = [1, 0, 0, 1, 0, 0], []
    for operands, op in ContentStream(page.get_contents(), reader).operations:
        if op == b'q':
            stack.append(ctm)
        elif op == b'Q':
            ctm = stack.pop()
        elif op == b'cm':
            ctm = mul([float(x) for x in operands], ctm)
        elif op == b'Do':
            form = xobjs[operands[0]].get_object()
            if form.get('/Subtype') != '/Form':
                continue
            m = [float(x) for x in form.get('/Matrix', [1, 0, 0, 1, 0, 0])]
            # pdfpages wraps the page in a form whose BBox is the MediaBox
            return mul(m, ctm)
    raise ValueError('no included page found')


def clean_uri(u):
    """Repair link targets that only some viewers tolerate (2026-11-17).

    Acrobat resolves a URI that does not start with a scheme as a path
    relative to the PDF file (Chrome forgives it): paper 206 has
    " https://..." (leading space), papers 413 and 494 "github.com/..." /
    "tklovln.github.io/..." without "https://".
    """
    u = u.strip()
    if not re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:', u):
        u = 'https://' + u
    return u


def tx(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def paper_starts(labels):
    """Proceedings page index of the first page of each paper, in order."""
    starts = []
    in_papers = False
    for line in open(TOC, encoding='utf-8'):
        if line.startswith('\\contentsline {chapter}{Papers'):
            in_papers = True
        elif in_papers and line.startswith('\\contentsline {section}'):
            page = re.search(r'\}\{(\d+)\}\{section\*\.\d+\}%$', line.strip())
            starts.append(labels.index(page.group(1)))
    return starts


def main():
    files = re.findall(r'\\includepaper(?:\[[^\]]*\])?\{.*\}\{.*\}\{(articles/[^}]+)\}',
                       open(PAPERS_TEX, encoding='utf-8').read())
    reader = PdfReader(PROC)
    labels = reader.page_labels
    starts = paper_starts(labels)
    assert len(starts) == len(files), (len(starts), len(files))

    writer = PdfWriter(clone_from=reader)
    n_uri = n_int = n_drop = n_fixed = 0
    for path, start in zip(files, starts):
        src = PdfReader(path)
        npages = len(src.pages)
        mats = [placement(reader.pages[start + k], reader) for k in range(npages)]
        named = {}
        for name, d in src.named_destinations.items():
            try:
                named[name] = d
            except Exception:
                pass
        for k, spage in enumerate(src.pages):
            m = mats[k]
            target = writer.pages[start + k]
            new = []
            for a in spage.get('/Annots') or []:
                a = a.get_object()
                if a.get('/Subtype') != '/Link':
                    continue
                x0, y0, x1, y1 = [float(v) for v in a['/Rect']]
                X0, Y0 = tx(m, x0, y0)
                X1, Y1 = tx(m, x1, y1)
                link = DictionaryObject({
                    NameObject('/Type'): NameObject('/Annot'),
                    NameObject('/Subtype'): NameObject('/Link'),
                    NameObject('/Rect'): ArrayObject([FloatObject(round(v, 3)) for v in
                                                      (min(X0, X1), min(Y0, Y1), max(X0, X1), max(Y0, Y1))]),
                    NameObject('/Border'): ArrayObject([NumberObject(0)] * 3),
                })
                if '/QuadPoints' in a:
                    q = [float(v) for v in a['/QuadPoints']]
                    out = []
                    for i in range(0, len(q), 2):
                        out += tx(m, q[i], q[i + 1])
                    link[NameObject('/QuadPoints')] = ArrayObject([FloatObject(round(v, 3)) for v in out])
                action = a.get('/A')
                action = action.get_object() if action is not None else None
                if action is not None and action.get('/S') == '/URI':
                    link[NameObject('/A')] = DictionaryObject({
                        NameObject('/S'): NameObject('/URI'),
                        NameObject('/URI'): TextStringObject(clean_uri(str(action['/URI'])))})
                    n_uri += 1
                    n_fixed += clean_uri(str(action['/URI'])) != str(action['/URI'])
                else:
                    # internal link: resolve to (page within paper, x, y)
                    dest = a.get('/Dest')
                    if dest is None and action is not None and action.get('/S') == '/GoTo':
                        dest = action.get('/D')
                    dest = dest.get_object() if hasattr(dest, 'get_object') else dest
                    if isinstance(dest, (str, bytes)) or not isinstance(dest, list):
                        d = named.get(str(dest))
                        if d is None:
                            n_drop += 1
                            continue
                        dpage = src.get_destination_page_number(d)
                        dx, dy = d.left, d.top
                    else:
                        dpage = src.get_page_number(dest[0].get_object())
                        dx = dest[2] if len(dest) > 2 else None
                        dy = dest[3] if len(dest) > 3 else None
                    if dpage is None or dpage < 0 or dpage >= npages:
                        n_drop += 1
                        continue
                    dm = mats[dpage]
                    fx = None if dx is None or isinstance(dx, NullObject) else float(dx)
                    fy = None if dy is None or isinstance(dy, NullObject) else float(dy)
                    X, Y = tx(dm, fx or 0, fy or 0)
                    link[NameObject('/Dest')] = ArrayObject([
                        writer.pages[start + dpage].indirect_reference, NameObject('/XYZ'),
                        NullObject() if fx is None else FloatObject(round(X, 3)),
                        NullObject() if fy is None else FloatObject(round(Y, 3)),
                        NullObject()])
                    n_int += 1
                new.append(writer._add_object(link))
            if new:
                annots = target.get('/Annots')
                annots = annots.get_object() if annots is not None else ArrayObject()
                annots.extend(new)
                target[NameObject('/Annots')] = annots
    tmp = PROC + '.tmp'
    writer.write(tmp)
    os.replace(tmp, PROC)
    print(f'{len(files)} papers: {n_uri} web links ({n_fixed} repaired), {n_int} internal links restored; '
          f'{n_drop} unresolvable internal links skipped')


if __name__ == '__main__':
    main()
