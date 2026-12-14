#!/usr/bin/env python3
import pdfminer.high_level
import pdfminer.layout
import pdfminer.settings
from pdfrw import PdfReader, PdfWriter
from pdfrw.findobjs import page_per_xobj
from pathlib import Path
from difflib import HtmlDiff, SequenceMatcher
import re
import unicodedata
import tempfile
import json


pdfminer.settings.STRICT = False
MAX_LEN = 2000
ABSTRACT_SIMILARITY = 0.97


def cleanup(text):
    text = text.strip()
    text = text.replace('-\n', '')
    text = text.replace('\n', ' ')
    text = text.replace('ﬁ', 'fi')
    text = text.replace('ﬂ', 'fl')
    text = text.replace('  ', ' ')
    return text


def normalise(text):
    """Letters and digits only, lower-cased. Text extracted from the split PDFs
    often loses its spaces and keeps the hyphen of a word broken across lines
    ("Vo-cal"), so comparisons are made on this form; the reports still show
    the original text."""
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', text.lower())


def surnames_in_order(metadata_authors, pdf_authors):
    """True if every metadata surname appears, in order, in the PDF author line."""
    haystack = normalise(pdf_authors)
    position = 0
    for name in metadata_authors:
        found = haystack.find(normalise(name.split(' ')[-1]), position)
        if found < 0:
            return False
        position = found + 1
    return True


def extract(raw_text):
    """Return (authors, title, abstract) from a paper's first page; any part
    that cannot be found is None (PDF text extraction varies by layout)."""
    authors = title = abstract = None
    # \s* after the comma: a line break often sits between the last author and
    # the opening quote of the title
    authors_title_match = re.search(r'At(?:-\n)?tri(?:-\n)?bu(?:-\n)?tion:\s*([^“]+?),\s*“([^”]+)”', raw_text)
    if authors_title_match:
        authors = cleanup(authors_title_match.group(1))
        title = cleanup(authors_title_match.group(2))
    # \W+ (not \W{2,}): some PDFs put a single line break after ABSTRACT
    abstract_match = re.search(r'ABSTRACT\W+(.+?)\W{2,}1\.\W+[A-Z]{5,}', raw_text, flags=re.DOTALL)
    if not abstract_match:
        abstract_match = re.search(r'ABSTRACT\W+(.+?)\W{2,}1\.?\W+Intro', raw_text, flags=re.DOTALL)
    if abstract_match:
        abstract = cleanup(abstract_match.group(1))
    return authors, title, abstract


def quality_control(metadata_path, articles_dir, control_dir):
    metadata_authors = []
    pdf_authors = []
    metadata_titles = []
    pdf_titles = []
    metadata_abstracts = []
    pdf_abstracts = []
    unparsed = []
    minor_abstracts = 0
    with open(metadata_path) as f:
        papers = json.load(f)
    for paper in papers:
        pdf_path = Path(articles_dir) / paper['extra']['split_file']
        with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
            first_page = list(page_per_xobj(PdfReader(pdf_path).pages[:1]))
            writer = PdfWriter(f.name)
            writer.addpages(first_page)
            writer.write()
            raw_text = pdfminer.high_level.extract_text(f.name)
        if not raw_text.strip():
            # no included page (split files rebuilt from tagged camera-readies
            # by tagged_split.py, 2026-11-30): the paper is the page itself
            raw_text = pdfminer.high_level.extract_text(str(pdf_path), page_numbers=[0])
        authors, title, abstract = extract(raw_text)
        label = f"{paper['extra']['split_file']} (#{paper['extra']['submission_id']})"
        missing = [name for name, value in (('authors/title', authors), ('abstract', abstract)) if value is None]
        if missing:
            # report and carry on: one unparseable layout must not stop the run
            unparsed.append(f"{label}: could not extract {', '.join(missing)} -- check by eye")
            print(unparsed[-1])
        if authors is not None:
            metadata_lastnames = [n.split(' ')[-1] for n in paper['author']]
            pdf_lastnames = [n.split(' ')[-1] for n in authors.replace(' and ', ',').split(',') if n]
            if not surnames_in_order(paper['author'], authors):
                metadata_authors.append(' '.join(metadata_lastnames))
                pdf_authors.append(' '.join(pdf_lastnames))
        if title is not None and normalise(title) != normalise(paper['title']):
            metadata_titles.append(paper['title'].upper())
            pdf_titles.append(title.upper())
        if abstract is not None and normalise(abstract) != normalise(paper['abstract']):
            # footnote markers, math symbols and ligatures make most abstracts
            # differ slightly; only substantive differences go in the report
            similarity = SequenceMatcher(None, normalise(abstract), normalise(paper['abstract'])).ratio()
            if similarity < ABSTRACT_SIMILARITY:
                metadata_abstracts.append(f'== {label} ({similarity:.0%} similar) ==')
                pdf_abstracts.append(f'== {label} ({similarity:.0%} similar) ==')
                metadata_abstracts.extend(paper['abstract'].split('. '))
                pdf_abstracts.extend(abstract.split('. '))
            else:
                minor_abstracts += 1

    diff = HtmlDiff(wrapcolumn=80)
    control_dir.mkdir(parents=True, exist_ok=True)
    with open(control_dir / 'author-diff.html', 'w') as f:
        f.write(diff.make_file(metadata_authors, pdf_authors, 'Authors in Metadata', 'Authors in PDFs'))
    with open(control_dir / 'title-diff.html', 'w') as f:
        f.write(diff.make_file(metadata_titles, pdf_titles, 'Titles in Metadata', 'Titles in PDFs'))
    with open(control_dir / 'unparsed.txt', 'w') as f:
        f.write('\n'.join(unparsed) + ('\n' if unparsed else ''))
    print(f'{minor_abstracts} abstracts differ only slightly (>= {ABSTRACT_SIMILARITY:.0%} similar); not listed')
    with open(control_dir / 'abstract-diff.html', 'w') as f:
        f.write(diff.make_file(metadata_abstracts, pdf_abstracts, 'Abstracts in Metadata', 'Abstracts in PDFs', context=True, numlines=1))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("split_metadata", help="JSON containing metadata for split PDFs")
    parser.add_argument("split_articles", help="directory containing the split PDF files")
    parser.add_argument("-o", "--output", required=True, help="output directory to diff pages to", type=Path, default='../202x_Proceedings_ISMIR/pdf-metadata-correspondence')

    args = parser.parse_args()
    quality_control(args.split_metadata, args.split_articles, args.output)
