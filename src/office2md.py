"""
Office (DOC/DOCX/PPTX) -> Markdown.
- DOC: textutil (macOS) or olefile UTF-16 binary recovery fallback
- DOCX: pandoc -> markdown
- PPTX: python-pptx with native markdown table output
"""
import os, sys, re, subprocess, shutil, tempfile, zipfile
import olefile

def _slugify(s):
    s = re.sub(r"[^\w\u4e00-\u9fff\-\.]+", "_", s)
    return re.sub(r"_+", "_", s).strip("_.")[:80]


def _recover_doc_via_olefile(src):
    """Last-resort recovery for NTKO / special .doc files by scanning UTF-16LE.

    Returns paragraph list or empty list.
    """
    try:
        ole = olefile.OleFileIO(src)
        data = ole.openstream("WordDocument").read()
        ole.close()
    except Exception:
        return []
    utf16 = data.decode("utf-16-le", errors="ignore")
    pattern = re.compile(
        r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef\u2000-\u206f"
        r"\u0020-\u007e\n\r\t、，。；：？！（）《》【】「」“”‘’]{8,}"
    )
    chunks = pattern.findall(utf16)
    chunks = [c.strip() for c in chunks if re.search(r"[\u4e00-\u9fff]{3,}", c)]
    # Dedup by prefix
    seen, out = set(), []
    for c in chunks:
        k = c[:30]
        if k in seen:
            continue
        seen.add(k)
        out.append(c)
    return out


def convert_doc_or_docx(src, out_md):
    base = os.path.splitext(os.path.basename(src))[0]
    os.makedirs(os.path.dirname(out_md) or ".", exist_ok=True)
    ext = src.lower().rsplit(".", 1)[-1]
    tmp_dir = None
    try:
        if ext == "doc":
            tmp_dir = tempfile.mkdtemp(prefix="doc2md_")
            tmp_docx = os.path.join(tmp_dir, "tmp.docx")
            if shutil.which("textutil"):
                r = subprocess.run(
                    ["textutil", "-convert", "docx", "-output", tmp_docx, src],
                    capture_output=True, text=True, timeout=300,
                )
                if r.returncode == 0 and os.path.exists(tmp_docx):
                    docx_path = tmp_docx
                else:
                    docx_path = None
            else:
                docx_path = None

            if not docx_path:
                # fallback to binary recovery
                paragraphs = _recover_doc_via_olefile(src)
                if not paragraphs:
                    raise RuntimeError("doc conversion failed and recovery yielded no text")
                with open(out_md, "w") as f:
                    f.write(f"# {base}\n\n")
                    f.write(f"<!-- source: {os.path.basename(src)} (recovered via olefile UTF-16 scan; paragraph order may differ from original) -->\n\n")
                    f.write("\n\n".join(paragraphs))
                return {"ok": True, "method": "olefile_recovery"}
        else:
            docx_path = src

        if not shutil.which("pandoc"):
            raise RuntimeError("pandoc not found; install pandoc")
        r = subprocess.run(
            ["pandoc", "-f", "docx", "-t", "gfm", "--wrap=none", docx_path, "-o", out_md],
            capture_output=True, text=True, timeout=600,
        )
        if r.returncode != 0:
            raise RuntimeError(f"pandoc failed: {r.stderr}")

        with open(out_md, "r", encoding="utf-8") as f:
            content = f.read()
        if not content.lstrip().startswith("#"):
            content = f"# {base}\n\n<!-- source: {os.path.basename(src)} -->\n\n" + content
        else:
            content = f"<!-- source: {os.path.basename(src)} -->\n\n" + content
        # Strip embedded images (base64 + file)
        content = re.sub(r"!\[[^\]]*\]\(data:[^)]+\)", "", content)
        content = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", content)
        with open(out_md, "w") as f:
            f.write(content)
        return {"ok": True, "method": "pandoc"}
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def convert_pptx(src, out_md):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    base = os.path.splitext(os.path.basename(src))[0]
    os.makedirs(os.path.dirname(out_md) or ".", exist_ok=True)
    prs = Presentation(src)
    out = [f"# {base}\n", f"<!-- source: {os.path.basename(src)}  slides: {len(prs.slides)} -->\n"]

    def shape_text(shape):
        if not shape.has_text_frame:
            return ""
        return "\n".join("".join(r.text for r in p.runs) for p in shape.text_frame.paragraphs).strip()

    def emit_table(shape):
        try:
            t = shape.table
        except Exception:
            return ""
        rows = []
        for r in t.rows:
            row = [("\n".join(p.text for p in c.text_frame.paragraphs)).strip().replace("\n", " ") for c in r.cells]
            rows.append(row)
        if not rows:
            return ""
        ncols = max(len(r) for r in rows)
        rows = [r + [""] * (ncols - len(r)) for r in rows]
        header, *body = rows
        md = "| " + " | ".join(header) + " |\n"
        md += "| " + " | ".join(["---"] * ncols) + " |\n"
        for r in body:
            md += "| " + " | ".join(r) + " |\n"
        return md

    for idx, slide in enumerate(prs.slides, 1):
        out.append(f"\n---\n\n## 幻灯片 {idx}\n")
        title = ""
        if slide.shapes.title and slide.shapes.title.has_text_frame:
            title = slide.shapes.title.text_frame.text.strip()
        if title:
            out.append(f"### {title}\n")
        text_chunks, tables_md = [], []
        for shape in slide.shapes:
            if hasattr(shape, "has_table") and shape.has_table:
                md = emit_table(shape)
                if md:
                    tables_md.append(md)
                continue
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                continue  # skip images per design
            txt = shape_text(shape)
            if txt and txt != title:
                text_chunks.append(txt)
        if text_chunks:
            out.append("\n\n".join(text_chunks))
        for j, m in enumerate(tables_md):
            out.append(f"\n**表 {idx}-{j+1}:**\n\n{m}")
        try:
            if slide.has_notes_slide:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    out.append(f"\n> 备注：{notes}\n")
        except Exception:
            pass

    with open(out_md, "w") as f:
        f.write("\n".join(out))
    return {"ok": True, "slides": len(prs.slides)}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python office2md.py input.{doc,docx,pptx} output.md")
        sys.exit(1)
    src, out_md = sys.argv[1], sys.argv[2]
    ext = src.lower().rsplit(".", 1)[-1]
    if ext in ("doc", "docx"):
        print(convert_doc_or_docx(src, out_md))
    elif ext == "pptx":
        print(convert_pptx(src, out_md))
    else:
        raise SystemExit(f"unsupported: {src}")
