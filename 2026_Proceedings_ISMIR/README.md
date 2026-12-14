# ISMIR 2026 Proceedings Builder

This folder contains the scripts, templates and source files used to build the
ISMIR 2026 Conference Proceedings. It started as a copy of
`2025_Proceedings_ISMIR/`; see "Changes from 2025" below.

## Overview

**Conference:** 27th International Society for Music Information Retrieval Conference (ISMIR 2026)
**Date:** November 8–12, 2026
**Location:** Abu Dhabi, United Arab Emirates
**ISBN:** 978-1-7327299-6-4
**Final Output:** 140 accepted papers in 14 sessions, compiled into a single PDF with full front matter

## Contents of the Book

- Cover (the attendee-brochure artwork, `external/2026_Cover.jpg`) and imprint
- Sponsors (by tier) and partners, with a donor acknowledgement
- Organizing committee and volunteers; Program Committee (meta-reviewers, reviewers)
- Awards (Test-of-Time, Best Paper, Best Student Paper, Best Reviewers)
- Preface from the General Co-Chairs
- Keynotes (4), Tutorials (6), Special Sessions and Majlis, Music Program
- Papers: 14 sessions, each opened by a divider page with its session chairs
- Author index

## Changes from 2025

1. **Session chairs on the session dividers** — `sessionchairs.tex` holds the
   onsite/online chairs per session; `\sessionchairs{Session N}` in `papers.tex`
   (from `scripts/templates/papers.tex`) prints them on the divider page.
2. **Hyperlinks inside papers** — pdfpages drops the camera-readies' link
   annotations. `00-run.sh` ends with `scripts/add_paper_links.py`, which copies
   every paper's web and in-paper links (citations, footnotes, figures) onto
   the proceedings pages, and repairs URIs that Acrobat would open as local
   files (missing `https://`, leading spaces).
3. **Alt text** — the book and the plain split files lose the tag structure of
   tagged camera-readies. `scripts/tagged_split.py` rebuilds those papers'
   split files from the authors' PDFs so they keep their alt text (run it after
   every split).
4. **Arabic script** — Arabic words are set with LuaLaTeX in `arabic/`
   (`make.sh`, Noto fonts under the OFL) and included as small PDFs, since the
   book itself is built with pdflatex.
5. **Logos sized by area** — `logos.tex` scales each logo to the same visible
   area within a tier, stepping down by tier; logos in `logos/2026/` are
   trimmed to their artwork.
6. **Front-matter extract** — `scripts/extract_front_matter.py` cuts the
   front matter plus all session dividers out of the built book for review.
7. **QC fallback** — `scripts/5_quality_control.py` also reads split files that
   are not wrapped by pdfpages (those made by `tagged_split.py`).

## File Structure

```
2026_Proceedings_ISMIR/
├── 00-run.sh                          # Main build script (pdflatex x3, author index, links)
├── 2026_Proceedings_ISMIR.tex         # Main LaTeX document
├── ismirproc.cls                      # Custom LaTeX class
├── authorindex.pl                     # Author index generator
├── TODO_2026.md                       # Local working notes (git-ignored)
│
├── Front matter:
│   ├── imprint.tex                    # Title page, editors, ISBN
│   ├── logos.tex                      # Sponsors, partners, donor
│   ├── organizers.tex                 # Organizing committee, volunteers
│   ├── committee.tex                  # Meta-reviewers, reviewers (generated)
│   ├── awards.tex                     # Awards
│   ├── preface.tex                    # Preface from the General Co-Chairs
│   ├── keynotes.tex                   # Keynotes
│   ├── tutorials.tex                  # Tutorials
│   ├── specialsessions.tex            # Special sessions and Majlis
│   ├── musicprogram.tex               # Music program
│   ├── sessionchairs.tex              # Session chairs, printed on the dividers
│   └── papers.tex                     # Paper includes (generated, committed)
│
├── arabic/                            # Arabic-script snippets (LuaLaTeX) and fonts
├── external/                          # Cover image, ISBN barcode
├── logos/2026/                        # Sponsor and partner logos (trimmed)
│
├── scripts/
│   ├── 1_generate_metadata_json.py    # CSV + camera-readies → JSON, articles/
│   ├── 2_generate_paper_tex.py        # Generate papers.tex (templates/papers.tex)
│   ├── 3_generate_committee_tex.py    # Generate committee.tex
│   ├── 4_split_proceedings_6digit.py  # Split the book into 000001.pdf ...
│   ├── 5_quality_control.py           # Split PDFs vs metadata
│   ├── 6_generate_final_outputs.py    # Archival JSON / overview.csv
│   ├── add_paper_links.py             # Restore links (run by 00-run.sh)
│   ├── tagged_split.py                # Split files that keep alt text
│   ├── extract_front_matter.py        # Front-matter extract for review
│   ├── sanitize_cmt_exports.py        # Strip reviewer identities from CMT exports
│   ├── prepare_metadata.py            # Merge CMT export and programme
│   └── ...                            # (other scripts as in 2025)
│
└── session-list.txt                   # The 14 sessions, in order (input to step 1)
```

Generated files (`articles/`, `paper-metadata*.json`,
`session-order.json`, `split_articles_6digit/`, `metadata_final/`,
`qc_report/`, PDFs) are not committed; see `.gitignore`.

## Build Process

### Input metadata

`cmt-metadata.csv` (not committed: it holds author emails) is the CMT paper
export, one row per accepted paper, with the columns `PaperID, Title,
Abstract, AuthorDetails, AuthorNames, AuthorEmails, PrimarySubjectArea,
SecondarySubjectAreas, OneLiner, SessionID`. `scripts/prepare_metadata.py`
builds it from the CMT export and the programme. Clean the raw CMT exports
first with `scripts/sanitize_cmt_exports.py -o <folder outside the repo>`,
which drops the reviewer names, emails and assignments.

### Prerequisites

- Python 3.11+ with `pip install -r scripts/requirements.txt`
- Ghostscript (used by step 1 to copy the camera-readies)
- pdflatex with standard packages (including `CJKutf8`), and Perl for
  `authorindex.pl`
- LuaLaTeX, only to rebuild the Arabic snippets (`arabic/make.sh`)

### Steps

```bash
cd scripts
# 1-2: metadata, articles/ and papers.tex
python 1_generate_metadata_json.py ../cmt-metadata.csv <camera-ready folder> \
  ../session-list.txt -o ../paper-metadata.json -s ../session-order.json \
  -d ../articles --year 2026
python 2_generate_paper_tex.py ../paper-metadata.json ../session-order.json -o ../papers.tex
# 3: Program Committee
python 3_generate_committee_tex.py ../committee.tex \
  --metareviewers_path <MetaReviewers.txt> --reviewers_path <Reviewers.txt>
cd ..

# build the book (set PYTHON=... to choose the interpreter for the link step)
./00-run.sh

# 4: split; --start_page = PDF page of the "Papers -- Session 1" divider
cd scripts
python 4_split_proceedings_6digit.py --start_page <PDF page> -o ../split_articles_6digit \
  -j ../paper-metadata-split.json ../2026_Proceedings_ISMIR.pdf \
  ../paper-metadata.json ../session-order.json
cd .. && python scripts/tagged_split.py 2026_Proceedings_ISMIR.pdf split_articles_6digit && cd scripts
# 5: quality control
python 5_quality_control.py -o ../qc_report ../paper-metadata-split.json ../split_articles_6digit
# 6: archival metadata; --start_page = printed page number of that divider
python 6_generate_final_outputs.py -o ../metadata_final --start_page <printed page> \
  ../paper-metadata-split.json ../session-order.json
```

The Zenodo upload follows the 2025 procedure (see
`../2025_Proceedings_ISMIR/README.md`, "Zenodo Upload").

## Important Notes

- **Page numbers.** Arabic numbering starts at Keynotes, so changes to the
  roman-numbered front matter (preface, awards, committee) do not move paper
  page numbers, but they do move the PDF page where Session 1 starts — update
  `--start_page` for step 4.
- **Ghostscript.** Some Ghostscript builds break the text layer of math
  symbols in figures when copying the camera-readies; check the result of
  step 1.
- **Names and affiliations.** One spelling and one affiliation per person
  throughout the book: the author's own 2026 paper first, then the CMT record.
  `scripts/3_generate_committee_tex.py` has a `PERSON_FIXES` table for this.

## Deliverables

1. `2026_Proceedings_ISMIR.pdf` — full proceedings
2. `split_articles_6digit/` — 140 individual paper PDFs (000001–000140)
3. `metadata_final/2026.json`, `2026_internal.json` — archival metadata
4. `metadata_final/overview.csv` — for the MiniConf website

## Contact

For questions about the 2026 proceedings build process:
- General Co-Chairs: Carlos Guedes, Kaustuv Kanti Ganguli, Gus Xia
- Publication Chair: Jingwei Zhao

## License

The proceedings compilation scripts are provided as-is for ISMIR conference
proceedings generation. Individual papers are © their respective authors and
licensed under CC-BY-4.0. The Noto Arabic fonts in `arabic/fonts/` are under
the SIL Open Font License (`OFL.txt`).

---

**Last Updated:** December 2026
**Built With:** LaTeX, Python 3.11+, pypdf, pdfrw, pdfminer.six
