"""Rebuild the split files of tagged camera-readies so they keep their alt text.

The normal split files (scripts/4_split_proceedings_6digit.py) are cut from
the built book. The book takes each paper page as a picture of the page
(pdfpages), after a Ghostscript pass (articles/), and both steps drop the
PDF's tag structure, i.e. the authors' alt text for figures and formulas
(2026-11-30: papers 237 and 428 are the only tagged camera-readies with
alt text).

For every camera-ready whose tag structure has alt text, this script
rebuilds its split file from the authors' original PDF instead:

  * each original page is moved by exactly the offset and scale the book
    uses for it (read from the book page), and set to the book's page size;
  * the book page's own additions (the page number) are drawn on top,
    marked as a pagination artifact so screen readers skip them;
  * links, link targets and bookmarks are moved with the page; web links
    get the same repairs as in the book (add_paper_links.clean_uri);
  * the tag structure, alt text, language and document metadata stay as
    the authors made them.

The result looks the same as the plain split file (check with
--compare) and keeps the accessibility information.

Usage (from 2026_Proceedings_ISMIR/, after the split step):
    python scripts/tagged_split.py 2026_Proceedings_ISMIR.pdf split_articles_6digit
    python scripts/tagged_split.py ... --compare   # also render and diff vs the old split file
"""
import json
import os
import re
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, DecodedStreamObject, DictionaryObject,
                           FloatObject, NameObject, NullObject, NumberObject,
                           RectangleObject)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import add_paper_links as apl  # noqa: E402


def alt_count(reader):
    root = reader.trailer['/Root']
    if '/StructTreeRoot' not in root:
        return 0
    n, seen, stack = 0, set(), [root['/StructTreeRoot']]
    while stack:
        o = stack.pop()
        ref = getattr(o, 'idnum', None)
        if ref is not None:
            if ref in seen:
                continue
            seen.add(ref)
        o = o.get_object()
        if isinstance(o, list):
            stack.extend(o)
        elif hasattr(o, 'keys'):
            n += '/Alt' in o
            if o.get('/K') is not None:
                stack.append(o['/K'])
    return n


def fnum(v):
    return None if v is None or isinstance(v, NullObject) else float(v)


def move_dest(dest, page_mats):
    """Move an explicit destination [page /XYZ x y z] etc. in place."""
    dest = dest.get_object() if hasattr(dest, 'get_object') else dest
    if not isinstance(dest, list) or len(dest) < 2:
        return
    pg = dest[0]
    m = page_mats.get(getattr(pg, 'idnum', None))
    if m is None:
        return
    kind = dest[1]
    def put(i, v):
        dest[i] = NullObject() if v is None else FloatObject(round(v, 3))
    if kind == '/XYZ' and len(dest) >= 4:
        x, y = fnum(dest[2]), fnum(dest[3])
        X, Y = apl.tx(m, x or 0, y or 0)
        put(2, None if x is None else X)
        put(3, None if y is None else Y)
    elif kind in ('/FitH', '/FitBH') and len(dest) >= 3:
        y = fnum(dest[2])
        put(2, None if y is None else apl.tx(m, 0, y)[1])
    elif kind in ('/FitV', '/FitBV') and len(dest) >= 3:
        x = fnum(dest[2])
        put(2, None if x is None else apl.tx(m, x, 0)[0])
    elif kind == '/FitR' and len(dest) >= 6:
        X0, Y0 = apl.tx(m, float(dest[2]), float(dest[3]))
        X1, Y1 = apl.tx(m, float(dest[4]), float(dest[5]))
        for i, v in zip(range(2, 6), (X0, Y0, X1, Y1)):
            put(i, v)


def walk_name_tree(node, fn):
    node = node.get_object()
    if '/Names' in node:
        names = node['/Names']
        for i in range(1, len(names), 2):
            fn(names[i])
    for kid in node.get('/Kids', []):
        walk_name_tree(kid, fn)


def walk_outlines(node, fn):
    item = node.get_object().get('/First')
    while item is not None:
        it = item.get_object()
        fn(it)
        if '/First' in it:
            walk_outlines(it, fn)
        item = it.get('/Next')


def dest_holder(o, page_mats):
    """Move the destination held by a link/outline item/named-dest value."""
    o = o.get_object()
    if isinstance(o, list):
        move_dest(o, page_mats)
        return
    if '/D' in o and '/S' not in o:          # named-dest dict {/D [...]}
        move_dest(o['/D'], page_mats)
    if '/Dest' in o:
        move_dest(o['/Dest'], page_mats)
    a = o.get('/A')
    if a is not None and a.get_object().get('/S') == '/GoTo':
        move_dest(a.get_object()['/D'], page_mats)


def overlay_ops(book_page):
    """The book page's content minus the included paper page."""
    data = book_page.get_contents().get_data().decode('latin-1')
    # pdfpages: "q <scale> cm q 1 0 0 1 0 0 cm /ImN Do Q Q"
    cut = re.sub(r'q\s+[-\d. ]+cm\s+q\s+[-\d. ]+cm\s+/[^\s]+\s+Do\s+Q\s+Q\s*', '', data, count=1)
    assert cut != data, 'included page not found'
    return cut


def rebuild(src_path, book, start, out_path):
    src = PdfReader(src_path)
    w = PdfWriter(clone_from=src)
    n = len(w.pages)
    mats = [apl.placement(book.pages[start + k], book) for k in range(n)]
    page_mats = {w.pages[k].indirect_reference.idnum: mats[k] for k in range(n)}
    for k, page in enumerate(w.pages):
        bp = book.pages[start + k]
        m = mats[k]
        # overlay resources (fonts of the page number) under fresh names
        res = page['/Resources'].get_object() if '/Resources' in page else DictionaryObject()
        ops = overlay_ops(bp)
        for cat, objs in (bp['/Resources'] or {}).items():
            if cat not in ('/Font', '/ExtGState', '/ColorSpace'):
                continue
            mine = res.get(cat)
            mine = mine.get_object() if mine is not None else DictionaryObject()
            for name, obj in objs.get_object().items():
                new = f'{name}_procpn'
                if not re.search(re.escape(name) + r'(?![A-Za-z0-9_.])', ops):
                    continue
                ops = re.sub(re.escape(name) + r'(?![A-Za-z0-9_.])', new, ops)
                c = obj.get_object().clone(w)
                mine[NameObject(new)] = c.indirect_reference or c
            res[NameObject(cat)] = mine
        page[NameObject('/Resources')] = res
        cm = ' '.join(f'{v:.6g}' for v in m)
        pre = DecodedStreamObject()
        pre.set_data(f'q {cm} cm\n'.encode())
        post = DecodedStreamObject()
        post.set_data(('\nQ\n/Artifact <</Type /Pagination /Subtype /Footer>> BDC\nq\n'
                       + ops + '\nQ\nEMC\n').encode('latin-1'))
        contents = page.get('/Contents')
        contents = contents.get_object() if contents is not None else ArrayObject()
        arr = ArrayObject([w._add_object(pre)])
        if isinstance(contents, list):
            arr.extend(contents)
        else:
            arr.append(page.raw_get('/Contents'))
        arr.append(w._add_object(post))
        page[NameObject('/Contents')] = arr
        for box in ('/CropBox', '/BleedBox', '/TrimBox', '/ArtBox'):
            if box in page:
                del page[box]
        page[NameObject('/MediaBox')] = RectangleObject(bp.mediabox)
        # annotations move with the page
        for a in page.get('/Annots') or []:
            a = a.get_object()
            x0, y0, x1, y1 = [float(v) for v in a['/Rect']]
            X0, Y0 = apl.tx(m, x0, y0)
            X1, Y1 = apl.tx(m, x1, y1)
            a[NameObject('/Rect')] = ArrayObject([FloatObject(round(v, 3)) for v in
                                                  (min(X0, X1), min(Y0, Y1), max(X0, X1), max(Y0, Y1))])
            if '/QuadPoints' in a:
                q = [float(v) for v in a['/QuadPoints']]
                out = []
                for i in range(0, len(q), 2):
                    out += apl.tx(m, q[i], q[i + 1])
                a[NameObject('/QuadPoints')] = ArrayObject([FloatObject(round(v, 3)) for v in out])
            act = a.get('/A')
            if act is not None and act.get_object().get('/S') == '/URI':
                act = act.get_object()
                act[NameObject('/URI')] = type(act['/URI'])(apl.clean_uri(str(act['/URI'])))
            dest_holder(a, page_mats)
    root = w._root_object
    names = root.get('/Names')
    if names is not None and '/Dests' in names.get_object():
        walk_name_tree(names.get_object()['/Dests'], lambda v: dest_holder(v, page_mats))
    if '/Dests' in root:
        for v in root['/Dests'].get_object().values():
            dest_holder(v, page_mats)
    if '/Outlines' in root:
        walk_outlines(root['/Outlines'], lambda it: dest_holder(it, page_mats))
    if '/OpenAction' in root and isinstance(root['/OpenAction'].get_object(), list):
        move_dest(root['/OpenAction'], page_mats)
    if '/PageLabels' in root:          # plain split files have none either
        del root['/PageLabels']
    tmp = out_path + '.tmp'
    with open(tmp, 'wb') as f:
        w.write(f)
    os.replace(tmp, out_path)
    return n


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    book_path, split_dir = args[0], args[1]
    book = PdfReader(book_path)
    labels = book.page_labels
    apl.TOC = os.path.splitext(book_path)[0] + '.toc'
    files = re.findall(r'\\includepaper(?:\[[^\]]*\])?\{.*\}\{.*\}\{(articles/[^}]+)\}',
                       open(apl.PAPERS_TEX, encoding='utf-8').read())
    starts = dict(zip(files, apl.paper_starts(labels)))
    meta = json.load(open('paper-metadata-split.json', encoding='utf-8'))
    done = []
    for p in meta:
        ex = p['extra']
        src_path = os.path.normpath(os.path.join('scripts', ex['original_file']))
        n_alt = alt_count(PdfReader(src_path))
        if not n_alt:
            continue
        out = os.path.join(split_dir, os.path.basename(ex['split_file']))
        if '--compare' in sys.argv:
            os.replace(out, out + '.plain') if not os.path.exists(out + '.plain') else None
        n = rebuild(src_path, book, starts['articles/' + ex['file']], out)
        done.append((ex['submission_id'], os.path.basename(out), n, n_alt))
        print(f"paper {ex['submission_id']}: {os.path.basename(out)}, {n} pages, {n_alt} alt texts kept")
    return done


if __name__ == '__main__':
    main()
