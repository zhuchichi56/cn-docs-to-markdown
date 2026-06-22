# cn-docs-to-markdown

> Batch-convert Chinese PDF / DOC / DOCX / PPTX into Markdown — built for Chinese business / government / feasibility-report documents.

[中文 README](README.md)

## Features

- **PDF**: PyMuPDF for text in reading order + pdfplumber for ruled tables
- **DOC**: `textutil` (macOS) → `pandoc`; falls back to direct UTF-16 binary recovery via `olefile` for unusual `.doc` files (e.g. NTKO-saved)
- **DOCX**: pandoc → GitHub-flavored Markdown
- **PPTX**: python-pptx with slide titles, tables, and speaker notes
- **Scanned PDFs**: optional [RapidOCR](https://github.com/RapidAI/RapidOCR) (14 MB ONNX model, ~0.7 s/page on M1)
- **Parallel** batch processing, **image-free** output, small footprint

## Install

```bash
pip install -r requirements.txt
brew install pandoc   # macOS DOCX conversion
```

## Usage

```bash
# Single file
python src/pdf2md.py input.pdf output.md [--ocr]
python src/office2md.py input.docx output.md

# Batch (recursive)
python -m src.batch /path/to/docs /path/to/output --workers 8 --ocr
```

`--ocr` only triggers RapidOCR on pages without an extractable text layer; digital PDFs are untouched.

## Real-world benchmark

Tested on 37 mixed Chinese feasibility-study documents (PDF/DOC/DOCX/PPTX, 470 MB total):

| Metric | Value |
|---|---|
| Success rate | **37 / 37 (100%)** |
| Time (M1 Pro, 8 workers) | ~6 min (incl. 87-page scanned PDF) |
| Output size | 4.5 MB (1.5 MB zipped) |
| Total Chinese chars | ~990 k |

### vs. other tools

| Tool | Success | Legacy `.doc` | Scanned OCR |
|---|---|---|---|
| **This** | **37/37** | ✅ 11/11 (incl. 2 NTKO recoveries) | ✅ RapidOCR |
| microsoft/markitdown 0.1.6 | 25/37 | ❌ 1/11 (rest = ImportError) | ❌ |
| MinerU 3.x | not benchmarked | n/a | ✅ |

Note: markitdown produces cleaner DOCX/PPTX tables, so this project still uses it as a secondary source for those formats when available.

## Design choices

- **No equations**: not needed for business reports; keeps the dep tree small
- **No page screenshots**: images bloat md files and clutter text
- **No cloud API**: fully offline, privacy-safe
- **Preserved page anchors**: `## 第 N 页` markers per page for cross-checking with source PDFs

## Known limitations

- Landscape PDF tables with 20+ narrow columns may produce concatenated numbers (no good workaround without ML layout models)
- Encrypted PDFs must be unlocked first
- Complex multi-merge DOCX tables fall back to raw HTML `<table>`
- `.doc` support relies on `textutil` (macOS); on Linux/Windows, install LibreOffice or pre-convert to `.docx`

## Credits

- [PyMuPDF](https://github.com/pymupdf/PyMuPDF) / [pdfplumber](https://github.com/jsvine/pdfplumber)
- [pandoc](https://pandoc.org/) / [python-pptx](https://github.com/scanny/python-pptx)
- [RapidOCR](https://github.com/RapidAI/RapidOCR) — tiny but fierce Chinese OCR
- [olefile](https://github.com/decalage2/olefile) — saved my bacon on weird `.doc` files

## License

MIT
