# Quick Start Guide - ISMIR 2026 Proceedings

If you just want to rebuild the ISMIR 2026 proceedings or adapt it for a future
year, follow this quick guide. `README.md` has the full workflow.

## Prerequisites

```bash
# 1. Python dependencies
python -m venv .venv
source .venv/bin/activate
pip install -r scripts/requirements.txt

# 2. pdflatex (with CJKutf8), Perl and Ghostscript
#    LuaLaTeX only if you change the Arabic snippets (arabic/make.sh)
```

## Quick Build (If You Already Have Everything)

```bash
./00-run.sh
```

This will:
- Compile the LaTeX document (3 passes) and generate the author index
- Restore the papers' hyperlinks (`scripts/add_paper_links.py`;
  set `PYTHON=...` to choose the interpreter)
- Output: `2026_Proceedings_ISMIR.pdf`

## Full Workflow (From Scratch)

### Step 1: Metadata and Papers

```bash
cd scripts
python 1_generate_metadata_json.py ../cmt-metadata.csv <camera-ready folder> \
  ../session-list.txt -o ../paper-metadata.json -s ../session-order.json \
  -d ../articles --year 2026
```

This copies the camera-readies to `articles/paper_NNN.pdf` (Ghostscript) and
writes `paper-metadata.json` and `session-order.json`.

### Step 2: Generate LaTeX Files

```bash
python 2_generate_paper_tex.py ../paper-metadata.json ../session-order.json -o ../papers.tex
python 3_generate_committee_tex.py ../committee.tex \
  --metareviewers_path <MetaReviewers.txt> --reviewers_path <Reviewers.txt>
cd ..
```

### Step 3: Compile

```bash
./00-run.sh
```

### Step 4: Split into Individual Papers

```bash
cd scripts
python 4_split_proceedings_6digit.py --start_page <PDF page> -o ../split_articles_6digit \
  -j ../paper-metadata-split.json ../2026_Proceedings_ISMIR.pdf \
  ../paper-metadata.json ../session-order.json
cd ..
python scripts/tagged_split.py 2026_Proceedings_ISMIR.pdf split_articles_6digit
```

`--start_page` is the PDF page of the "Papers -- Session 1" divider.
`tagged_split.py` rebuilds the split files of tagged camera-readies so they
keep their alt text.

### Step 5: Check and Generate Archival Files

```bash
cd scripts
python 5_quality_control.py -o ../qc_report ../paper-metadata-split.json ../split_articles_6digit
python 6_generate_final_outputs.py -o ../metadata_final --start_page <printed page> \
  ../paper-metadata-split.json ../session-order.json
```

`--start_page` here is the printed page number of the Session 1 divider.
This creates `2026.json`, `2026_internal.json` and `overview.csv` (MiniConf).

### Front Matter for Review

```bash
python scripts/extract_front_matter.py 2026_Proceedings_ISMIR.pdf \
  Proceedings_2026_FrontMatter.pdf
```

## Common Issues

**LaTeX stops at an error prompt:** run `./00-run.sh </dev/null` so a
LaTeX error ends the build instead of waiting for input.

**Unicode character errors:** wrap CJK text in `\begin{CJK}{UTF8}{mj}...\end{CJK}`;
Arabic goes through `arabic/` (`\arabicword{...}`).

**Links in papers do not work:** check that the last step of `00-run.sh`
(`add_paper_links.py`) ran; it needs pypdf.

**Wrong page numbers in split PDFs:** adjust `--start_page` to the PDF page
where the Session 1 divider is.

## Adapting for Future Years

1. Copy this folder and rename the year in file names and content
2. Replace the cover in `external/` and the logos in `logos/<year>/`
3. Update the `.tex` files (committee, sponsors, awards, preface, programme)
4. Follow the workflow above
