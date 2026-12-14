#!/usr/bin/env python3
"""Strip reviewer-identifying and misleading columns from the CMT exports.

CMT's ".xls" files are really SpreadsheetML (XML). We rewrite them in the same
format so they still open in Excel, and also emit plain CSVs for the build
pipeline.

Dropped columns, and why:
  Papers.xls
    Reviewers, Reviewer Emails             - links reviewers to specific papers
    MetaReviewers, MetaReviewer Emails     - ditto
    SeniorMetaReviewers, ...Emails         - ditto
    Q4 (Reviewer)                          - free-text field; 33 of 140 values
                                             are reviewer/meta-reviewer emails
    Files                                  - points at the ORIGINAL anonymous
                                             submission, not the camera-ready
  Reviews.xls      Reviewer Name, Reviewer Email
  MetaReviews.xls  Meta-Reviewer Name, Meta-Reviewer Email

Reviewer Number is kept: it is a per-paper index (1, 2, 3), not an identity.

Usage (from scripts/; the 2026 output went to _source_2026/, which is
git-ignored -- never write the output inside the committed folders):
    python sanitize_cmt_exports.py -i ~/Downloads -o ../../_source_2026
"""

import argparse
import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SS = 'urn:schemas-microsoft-com:office:spreadsheet'
NS = f'{{{SS}}}'

DROP = {
    'Papers.xls': [
        'Reviewers', 'Reviewer Emails',
        'MetaReviewers', 'MetaReviewer Emails',
        'SeniorMetaReviewers', 'SeniorMetaReviewerEmails',
        'Q4 (Reviewer)',
        'Files',
    ],
    'Reviews.xls': ['Reviewer Name', 'Reviewer Email'],
    'MetaReviews.xls': ['Meta-Reviewer Name', 'Meta-Reviewer Email'],
}


def dense_cells(row):
    """Return the row's cells as a dense list, honouring sparse ss:Index."""
    out, idx = [], 0
    for cell in row.findall(f'{NS}Cell'):
        si = cell.get(f'{NS}Index')
        if si:
            idx = int(si) - 1
        while len(out) < idx:
            out.append(None)
        out.append(cell)
        idx += 1
    return out


def text_of(cell):
    if cell is None:
        return ''
    data = cell.find(f'{NS}Data')
    return (data.text or '') if data is not None else ''


def sanitize(src, dst, csv_dst, drop_names):
    ET.register_namespace('', SS)
    ET.register_namespace('x', 'urn:schemas-microsoft-com:office:excel')
    ET.register_namespace('ss', SS)
    ET.register_namespace('html', 'http://www.w3.org/TR/REC-html40')

    tree = ET.parse(src)
    dropped, rows_out = [], []

    for sheet in tree.getroot().findall(f'{NS}Worksheet'):
        table = sheet.find(f'{NS}Table')
        rows = table.findall(f'{NS}Row')
        if len(rows) < 2:
            continue

        header = [text_of(c) for c in dense_cells(rows[1])]
        keep = [i for i, h in enumerate(header) if h not in drop_names]
        dropped = [h for h in header if h in drop_names]

        # header row is index 1; row 0 is the sheet's title banner
        for row in rows[1:]:
            cells = dense_cells(row)
            kept = [cells[i] if i < len(cells) else None for i in keep]
            for cell in list(row):
                row.remove(cell)
            for cell in kept:
                if cell is None:
                    cell = ET.SubElement(row, f'{NS}Cell')
                    ET.SubElement(cell, f'{NS}Data').set(f'{NS}Type', 'String')
                else:
                    cell.attrib.pop(f'{NS}Index', None)
                    row.append(cell)
            rows_out.append([text_of(c) for c in kept])

        # Table's declared dimensions must match the new column count
        table.attrib.pop(f'{NS}ExpandedColumnCount', None)
        for col in table.findall(f'{NS}Column'):
            table.remove(col)

    tree.write(dst, encoding='utf-8', xml_declaration=True)

    with open(csv_dst, 'w', encoding='utf-8', newline='') as fp:
        csv.writer(fp).writerows(rows_out)

    return dropped, rows_out


def main():
    parser = argparse.ArgumentParser(
        description='Strip reviewer-identifying columns from the CMT exports '
                    '(Papers.xls, Reviews.xls, MetaReviews.xls).')
    parser.add_argument('-i', '--input_dir', type=Path, default=Path.home() / 'Downloads',
                        help='folder holding the raw CMT exports (default: ~/Downloads)')
    parser.add_argument('-o', '--output_dir', type=Path, required=True,
                        help='folder for the sanitized .xls and .csv files; keep it '
                             'outside the repository or git-ignored (e.g. ../../_source_2026)')
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, drop_names in DROP.items():
        src = args.input_dir / name
        if not src.exists():
            print(f'SKIP {name}: not found in {args.input_dir}')
            continue
        dst = args.output_dir / name
        csv_dst = args.output_dir / (src.stem + '.csv')
        dropped, rows = sanitize(src, dst, csv_dst, drop_names)
        missing = [d for d in drop_names if d not in dropped]
        print(f'{name}: dropped {len(dropped)} columns -> {dst.name}, {csv_dst.name}')
        for d in dropped:
            print(f'    - {d}')
        if missing:
            print(f'    !! not present in file: {missing}')
        print(f'    {len(rows) - 1} data rows, {len(rows[0])} columns remain')


if __name__ == '__main__':
    main()
