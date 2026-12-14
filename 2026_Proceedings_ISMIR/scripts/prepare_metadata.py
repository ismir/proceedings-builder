#!/usr/bin/env python3
"""Build cmt-metadata.csv and session-list.txt for the ISMIR 2026 proceedings.

Two inputs:
  * the sanitized CMT paper export (_source_2026/Papers.csv), which already
    carries every field the pipeline needs except the session assignment
  * the programme, either

      - the published Detailed Program PDF (one page per paper session). This
        is the authoritative source once the programme is out, but it prints
        presentation slots (PS-01-01) rather than CMT paper IDs, so papers are
        matched to it by title.

      - or the early planning workbook, whose "Session to Papers" sheet is a
        grid of session columns (PS-01 ...) by paper rows holding paper IDs.

The format is picked from the file extension.
"""

import argparse
import csv
import re
import sys
import unicodedata
from pathlib import Path

import openpyxl
import pypdf

FIELDNAMES = [
    'PaperID', 'Title', 'Abstract', 'AuthorDetails', 'AuthorNames',
    'AuthorEmails', 'PrimarySubjectArea', 'SecondarySubjectAreas',
    'OneLiner', 'SessionID',
]

# CMT column -> pipeline column. 'Authors' holds "Name (Affiliation)*" and
# 'Author Names' holds "Last, First*" -- which is exactly the split the
# pipeline wants, so no parsing is needed.
COLUMN_MAP = {
    'Title': 'Paper Title',
    'Abstract': 'Abstract',
    'AuthorDetails': 'Authors',
    'AuthorNames': 'Author Names',
    'AuthorEmails': 'Author Emails',
    'PrimarySubjectArea': 'Primary Subject Area',
    'SecondarySubjectAreas': 'Secondary Subject Areas',
    'OneLiner': 'Q1 (Main message)',
}


def _fold(text):
    """Aggressively normalise text so titles survive PDF line wrapping."""
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', text.lower()).strip()


def read_program_pdf(path, titles):
    """Return {session name: [paper id, ...]} from the Detailed Program PDF.

    The PDF prints presentation slots (PS-01-01), not CMT paper IDs, so each
    page is searched for the known paper titles and the papers are ordered by
    where their title appears on the page.
    """
    folded = {pid: _fold(title) for pid, title in titles.items()}
    sessions = {}
    reader = pypdf.PdfReader(str(path))
    for number, page in enumerate(reader.pages, 1):
        raw = page.extract_text() or ''
        text = _fold(raw)
        found = sorted((text.find(t), pid) for pid, t in folded.items()
                       if text.find(t) >= 0)
        slots = len(re.findall(r'PS-\d\d-\d\d', raw))
        if slots and len(found) != slots:
            sys.exit(f'ERROR: page {number} lists {slots} papers but '
                     f'{len(found)} titles matched; check for a retitled paper')
        if found:
            sessions[f'Session {number}'] = [pid for _, pid in found]
    return sessions


def session_display_name(code):
    """Turn the schedule's internal code (``PS-01``) into the name printed in
    the proceedings (``Session 1``), which is what the chapter dividers and the
    table of contents show."""
    match = re.fullmatch(r'PS-0*(\d+)', code)
    return f'Session {int(match.group(1))}' if match else code


def read_schedule(path, sheet='Session to Papers'):
    """Return {session name: [paper id, ...]} in presentation order."""
    rows = list(openpyxl.load_workbook(path, data_only=True)[sheet].iter_rows(values_only=True))
    header = rows[0]
    columns = [(i, str(h).strip()) for i, h in enumerate(header)
               if h and str(h).strip().startswith('PS-')]

    sessions = {}
    for index, name in columns:
        ids = []
        for row in rows:
            label = row[0]
            if not label or not str(label).startswith('Paper-'):
                continue
            value = row[index] if index < len(row) else None
            if value is None or str(value).strip() == '':
                continue
            ids.append(int(float(value)))
        sessions[session_display_name(name)] = ids
    return sessions


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('papers_csv', type=Path, help='sanitized CMT Papers.csv')
    parser.add_argument('schedule', type=Path,
                        help='Detailed Program PDF, or the planning workbook')
    parser.add_argument('-o', '--output', type=Path, default=Path('cmt-metadata.csv'))
    parser.add_argument('-s', '--session_list', type=Path, default=Path('session-list.txt'))
    parser.add_argument('--sheet', default='Session to Papers')
    args = parser.parse_args()

    with open(args.papers_csv, encoding='utf-8') as fp:
        papers = {int(row['Paper ID']): row for row in csv.DictReader(fp)}

    if args.schedule.suffix.lower() == '.pdf':
        titles = {pid: row['Paper Title'] for pid, row in papers.items()}
        sessions = read_program_pdf(args.schedule, titles)
    else:
        sessions = read_schedule(args.schedule, args.sheet)

    scheduled = [pid for ids in sessions.values() for pid in ids]
    missing = sorted(set(scheduled) - set(papers))
    unscheduled = sorted(set(papers) - set(scheduled))
    duplicated = sorted({p for p in scheduled if scheduled.count(p) > 1})
    if missing:
        sys.exit(f'ERROR: scheduled but absent from the CMT export: {missing}')
    if duplicated:
        sys.exit(f'ERROR: paper scheduled into more than one session: {duplicated}')
    if unscheduled:
        sys.exit(f'ERROR: accepted but not scheduled: {unscheduled}')

    rows = []
    for name, ids in sessions.items():
        for position, paper_id in enumerate(ids, 1):
            source = papers[paper_id]
            row = {'PaperID': paper_id, 'SessionID': f'{name}:{position}'}
            for target, column in COLUMN_MAP.items():
                row[target] = (source.get(column) or '').strip()
            rows.append(row)

    rows.sort(key=lambda r: int(r['PaperID']))

    with open(args.output, 'w', encoding='utf-8', newline='') as fp:
        writer = csv.DictWriter(fp, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    with open(args.session_list, 'w', encoding='utf-8') as fp:
        fp.writelines(f'{name}\n' for name in sessions)

    print(f'{args.output}: {len(rows)} papers')
    print(f'{args.session_list}: {len(sessions)} sessions')
    for name, ids in sessions.items():
        print(f'    {name}: {len(ids)} papers')


if __name__ == '__main__':
    main()
