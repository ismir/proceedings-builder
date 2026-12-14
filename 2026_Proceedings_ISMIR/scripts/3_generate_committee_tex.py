#!/usr/bin/env python3
import csv
import re
import unicodedata
import warnings

from unidecode import unidecode

# Characters that pdflatex can only typeset inside a CJK environment. Kept as a
# safety net: romanise() should mean nothing reaches the output in CJK, but if a
# name ever slips through, this stops the build from failing outright.
CJK_RUN = re.compile(
    r'[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f'
    r'\uac00-\ud7af\u3040-\u30ff]+')

# The committee list is printed in Latin script, so names registered with CMT in
# another script are romanised. unidecode handles alphabetic scripts well (Greek,
# Cyrillic), but transliterates CJK character by character -- "鑫艺" becomes
# "Xin Yi " rather than "Xinyi". Map those by hand here, keyed on the exact
# string as it appears in the CMT export.
NAME_OVERRIDES = {
    '鑫艺': 'Xinyi',            # given name of 鑫艺 李
    '李': 'Li',                # family name
    '华南师范大学': 'South China Normal University',
}

# Name / affiliation consistency fixes (2026-11-09), so each person is printed
# the same way throughout the front matter. Keyed on the name as built from
# the CMT export; value is (printed name, printed affiliation or None to keep).
# Precedence: the person's own paper in these proceedings (name as printed,
# first listed affiliation, department dropped) > CMT reviewer record >
# web / Publication Chair. See CHANGES in TODO_2026.md.
PERSON_FIXES = {
    # name and affiliation as in their 2026 papers
    'Andre Holzapfel': ('André Holzapfel', 'KTH Royal Institute of Technology'),        # paper 320
    'Chris Donahue': (None, 'Carnegie Mellon University'),                              # papers 182, 444
    'Carlos Vaquero': ('Carlos Vaquero Patricio', None),                             # paper 206 (Publication Chair 2026-11-17)
    'Florence Leve': ('Florence Levé', 'Université de Picardie Jules Verne'),           # Publication Chair 2026-11-12 (paper 322 lists Lille first)
    'Gabriel Meseguer Brocal': ('Gabriel Meseguer-Brocal', 'Deezer Research'),          # paper 327
    'Gaël Richard': (None, 'Télécom Paris'),                                            # paper 195
    'Geoffroy Peeters': (None, 'Télécom Paris'),                                        # paper 315
    'Martin A. Rohrmeier': ('Martin Rohrmeier', 'École Polytechnique Fédérale de Lausanne'),  # papers 397, 405
    'David B. Braun': ('David Braun', None),                                            # paper 141
    'Julien PM Guinot': ('Julien Guinot', None),                                        # paper 120
    'Konstantinos Theodoros Tsamis': ('Konstantinos-Theodoros Tsamis', None),           # paper 188
    'Luca A. Lanzendoerfer': ('Luca A. Lanzendörfer', None),                            # paper 372
    'Marco A. Martinez Ramirez': ('Marco A. Martínez-Ramírez', None),                   # paper 139
    'Yen Tung Yeh': ('Yen-Tung Yeh', None),                                             # papers 84, 126
    'Yun-Ning Hung': ('Yun-Ning (Amy) Hung', None),                                     # paper 126
    # CMT record malformed
    'Jan Hajič, jr.': ('Jan Hajič jr.', None),                  # suffix sat in the last-name field
    'Stephen Downie': (None, 'University of Illinois Urbana-Champaign'),  # CMT: "organization"; illinois.edu address
    # Publication Chair confirmed CUHK (organizing committee); CMT says ByteDance
    'Qiuqiang Kong': (None, 'The Chinese University of Hong Kong'),
    # main affiliation only (Publication Chair 2026-11-09): drop lab/department,
    # keep the first of several
    'Ethan Manilow': (None, 'Northwestern University'),            # CMT: Interactive Audio Lab, Northwestern University
    'Tom Collins': (None, 'University of Miami'),                  # CMT: University of Miami; MAIA, Inc.
    'Noah A. Smith': (None, 'University of Washington'),           # CMT: ... and Allen Institute for AI
    'Changhong Wang': (None, 'Télécom Paris'),                     # CMT: Telecom Paris, Institut polytechnique de Paris
    'Mohamed Sordo': (None, 'SiriusXM'),                           # Publication Chair 2026-11-16 (CMT: Pandora)
    'Jaehun Kim': (None, 'Pandora'),                               # CMT: Pandora / SiriusXM
}
_fixed = []

_romanised = []
_recapitalised = []

# Generational and honorific suffixes that are legitimately all-caps and must
# not be title-cased ("Julius Smith III" must not become "Julius Smith Iii").
CAPS_KEEP = {'II', 'III', 'IV', 'VI', 'VII', 'JR', 'JR.', 'SR', 'SR.'}


def fix_caps(text):
    """Title-case tokens typed entirely in capitals.

    Some people register with CMT in all caps ("SUMIT KUMAR", "Yinghao MA").
    Only fully-uppercase tokens are touched, so names that carry deliberate
    internal capitals -- McFee, BabaAli, van Dijk -- are left exactly as typed.
    """
    out = []
    for token in (text or '').split():
        letters = [c for c in token if c.isalpha()]
        if len(letters) >= 2 and all(c.isupper() for c in letters) and token.upper() not in CAPS_KEEP:
            fixed = token.title()
            _recapitalised.append((token, fixed))
            out.append(fixed)
        else:
            out.append(token)
    return ' '.join(out)


def is_latin(text):
    return all(ord(c) < 0x250 or unicodedata.combining(c) for c in text)


def romanise(text):
    """Return text in Latin script, recording anything that had to be changed."""
    text = (text or '').strip()
    if not text or is_latin(text):
        return text
    if text in NAME_OVERRIDES:
        out = NAME_OVERRIDES[text]
    else:
        # collapse the runs of spaces unidecode leaves between CJK characters
        out = re.sub(r'\s+', ' ', unidecode(text)).strip()
    _romanised.append((text, out))
    return out


def cjk_safe(text):
    """Wrap any CJK run so pdflatex can typeset it (see 2025 keynotes.tex)."""
    return CJK_RUN.sub(lambda m: r'\begin{CJK}{UTF8}{mj}' + m.group(0) + r'\end{CJK}', text)


def format_reviewers(file_path, affiliation=True):
    with open(file_path) as f:
        csv_file = csv.DictReader(f, dialect=csv.excel_tab)
        rows = [row for row in csv_file]
    reviewers = []
    for row in sorted(rows, key=lambda d: unidecode(romanise(d['Last Name'])).upper()):
        if int(row['Completed']) > 0:
            first = fix_caps(romanise(row['First Name']))
            middle = ' '.join([i if len(i) > 1 else f'{i}.' for i in romanise(row['Middle Initial (optional)']).split()])
            last = fix_caps(romanise(row['Last Name']))
            org = romanise(row['Organization']).replace('&', r'\&') if affiliation else ''
            built = '{}{} {}'.format(first, f' {middle}' if middle else '', last)
            display = built
            if built in PERSON_FIXES:
                new_name, new_org = PERSON_FIXES[built]
                _fixed.append(built)
                display = new_name or built
                if new_org and affiliation:
                    org = new_org.replace('&', r'\&')
            reviewers.append(cjk_safe('{}{}'.format(display, f', {org}' if org else '')) + '\\\\\n')
    return reviewers


def write_committee_tex(output_path, metareviewers_path, reviewers_path):
    with open(output_path, 'w') as f:
        f.writelines([
            r'\section*{Program Committee}', '\n\n',
            r'\needspace{6\baselineskip}', '\n',
            r'\subsection*{Meta-Reviewers}', '\n\n',
            r'\begin{reviewers}', '\n',
            *format_reviewers(metareviewers_path, affiliation=True),
            r'\end{reviewers}', '\n\n\n',
            # without this the "Reviewers" heading can land alone at the
            # foot of a page, with the names starting on the next one
            r'\needspace{6\baselineskip}', '\n',
            r'\subsection*{Reviewers}', '\n\n',
            r'\begin{multicols}{3}', '\n',
            r'\begin{reviewers}', '\n',
            *format_reviewers(reviewers_path, affiliation=False),
            r'\end{reviewers}', '\n',
            r'\end{multicols}', '\n',
        ])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Create committee.tex file', formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('output_path', help='Path to output tex file')
    parser.add_argument('--metareviewers_path', help='Path to txt file exported from CMT3 containing meta reviewers', default='../202x_Proceedings/MetaReviewers-1.txt')
    parser.add_argument('--reviewers_path', help='Path to txt file exported from CMT3 containing reviewers', default='../202x_Proceedings/Reviewers-1.txt')

    args = parser.parse_args()
    write_committee_tex(args.output_path, args.metareviewers_path, args.reviewers_path)

    unused = sorted(set(PERSON_FIXES) - set(_fixed))
    if unused:
        print('PERSON_FIXES entries that matched nobody (check spelling):', unused)

    if _recapitalised:
        seen = sorted(set(_recapitalised))
        print(f'Re-capitalised {len(seen)} all-caps tokens:')
        for original, out in seen:
            print(f'    {original}  ->  {out}')

    if _romanised:
        seen = sorted(set(_romanised))
        print(f'Romanised {len(seen)} non-Latin entries -- please check each:')
        for original, out in seen:
            print(f'    {original}  ->  {out}')
