"""
PDF -> Markdown converter for Chinese feasibility reports / business docs.

Features:
- Text in reading order via PyMuPDF
- Table extraction via pdfplumber (works on most digital tables)
- Auto-detects scanned pages and runs RapidOCR (lightweight 14 MB onnx model)
- No page screenshots in output (pure text + markdown tables)
"""
import os, sys, re
import fitz
import pdfplumber

ASSET_OFF = True  # never embed page screenshots

def _refflow_paragraph(text):
    paragraphs = re.split(r"\n{2,}", text)
    cleaned = []
    for p in paragraphs:
        p = re.sub(r"[ \t]+\n", "\n", p)
        p = re.sub(r"(?<=[\u4e00-\u9fff，。；：、])\n(?=[\u4e00-\u9fff])", "", p)
        cleaned.append(p.strip())
    return "\n\n".join(c for c in cleaned if c)


def _extract_tables_md(pdf_path, page_index):
    mds = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            if page_index >= len(pdf.pages):
                return mds
            page = pdf.pages[page_index]
            tables = page.extract_tables(table_settings={
                "vertical_strategy": "lines",
                "horizontal_strategy": "lines",
                "snap_tolerance": 3,
            })
            for t in tables:
                if not t or len(t) < 2:
                    continue
                rows = [[(c or "").replace("\n", " ").strip() for c in row] for row in t]
                ncols = max(len(r) for r in rows)
                if ncols < 2:
                    continue
                non_empty = sum(1 for r in rows for c in r if c)
                if non_empty < 2:
                    continue
                rows = [r + [""] * (ncols - len(r)) for r in rows]
                header, *body = rows
                md = "| " + " | ".join(header) + " |\n"
                md += "| " + " | ".join(["---"] * ncols) + " |\n"
                for r in body:
                    md += "| " + " | ".join(r) + " |\n"
                mds.append(md)
    except Exception as e:
        sys.stderr.write(f"pdfplumber error p{page_index}: {e}\n")
    return mds


def _maybe_ocr_page(page, ocr_engine):
    """Render a page to image and run OCR. Returns recognized text."""
    if ocr_engine is None:
        return ""
    import numpy as np
    from PIL import Image
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    arr = np.array(img)
    result, _ = ocr_engine(arr)
    if not result:
        return ""
    items = []
    for box, text, conf in result:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        items.append((min(ys), min(xs), text, conf))
    items.sort()
    skip = {"由扫描全能王扫描创建", "扫描全能王"}
    lines = []
    for _, _, text, conf in items:
        text = text.strip()
        if not text or text in skip or conf < 0.4:
            continue
        lines.append(text)
    return "\n".join(lines)


def convert_pdf(pdf_path, out_md_path, ocr_engine=None):
    base = os.path.splitext(os.path.basename(pdf_path))[0]
    doc = fitz.open(pdf_path)
    npages = doc.page_count

    # Detect scanned
    text_total = 0
    image_only = 0
    for page in doc:
        t = page.get_text("text").strip()
        text_total += len(t)
        if len(t) < 20 and page.get_images():
            image_only += 1
    avg_text = text_total / max(1, npages)
    is_scanned = avg_text < 50 and image_only > npages * 0.7

    lines_out = [f"# {base}\n",
                 f"<!-- source: {os.path.basename(pdf_path)}  pages: {npages}  scanned: {is_scanned} -->\n"]

    for i, page in enumerate(doc):
        page_no = i + 1
        lines_out.append(f"\n---\n\n## 第 {page_no} 页\n")

        if is_scanned:
            ocr_text = _maybe_ocr_page(page, ocr_engine)
            if ocr_text:
                lines_out.append(ocr_text)
            continue

        # Digital page
        text = page.get_text("text").strip()
        if text:
            lines_out.append(_refflow_paragraph(text))

        mds = _extract_tables_md(pdf_path, i)
        for j, m in enumerate(mds):
            lines_out.append(f"\n**表 {page_no}-{j+1}:**\n\n{m}")

    doc.close()
    os.makedirs(os.path.dirname(out_md_path) or ".", exist_ok=True)
    with open(out_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines_out))
    return {"pages": npages, "scanned": is_scanned}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python pdf2md.py input.pdf output.md [--ocr]")
        sys.exit(1)
    pdf, out_md = sys.argv[1], sys.argv[2]
    ocr = None
    if "--ocr" in sys.argv:
        from rapidocr_onnxruntime import RapidOCR
        ocr = RapidOCR()
    print(convert_pdf(pdf, out_md, ocr))
