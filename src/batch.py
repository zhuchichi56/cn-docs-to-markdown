"""
Batch convert a folder of mixed PDF/DOC/DOCX/PPTX into Markdown.

Usage:
    python -m src.batch INPUT_DIR OUTPUT_DIR [--ocr] [--workers N]

- --ocr enables RapidOCR for scanned PDFs (requires rapidocr-onnxruntime).
- --workers parallel processes (default 4).
"""
import os, sys, argparse, time, json, traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdf2md import convert_pdf
from office2md import convert_doc_or_docx, convert_pptx


def collect(src_dir):
    items = []
    for root, _, files in os.walk(src_dir):
        for name in files:
            if name.startswith("."):
                continue
            ext = name.lower().rsplit(".", 1)[-1]
            if ext in ("pdf", "doc", "docx", "pptx"):
                items.append(os.path.join(root, name))
    return sorted(items)


def out_path_for(src, src_dir, out_dir):
    rel = os.path.relpath(src, src_dir)
    base, _ = os.path.splitext(rel)
    return os.path.join(out_dir, base + ".md")


def _worker(args):
    src, out_path, use_ocr = args
    ext = src.lower().rsplit(".", 1)[-1]
    t0 = time.time()
    try:
        if ext == "pdf":
            ocr = None
            if use_ocr:
                try:
                    from rapidocr_onnxruntime import RapidOCR
                    ocr = RapidOCR()
                except Exception as e:
                    sys.stderr.write(f"OCR disabled: {e}\n")
            r = convert_pdf(src, out_path, ocr_engine=ocr)
        elif ext in ("doc", "docx"):
            r = convert_doc_or_docx(src, out_path)
        elif ext == "pptx":
            r = convert_pptx(src, out_path)
        else:
            return {"src": src, "ok": False, "error": "unsupported ext"}
        return {"src": src, "ok": True, "result": r, "seconds": round(time.time() - t0, 1)}
    except Exception as e:
        return {"src": src, "ok": False, "error": str(e), "traceback": traceback.format_exc(),
                "seconds": round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--ocr", action="store_true", help="enable RapidOCR for scanned PDFs")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    items = collect(args.src_dir)
    os.makedirs(args.out_dir, exist_ok=True)
    tasks = [(src, out_path_for(src, args.src_dir, args.out_dir), args.ocr) for src in items]
    log = []
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(_worker, t): t for t in tasks}
        for i, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            log.append(r)
            mark = "OK  " if r["ok"] else "FAIL"
            print(f"[{i}/{len(tasks)}] {mark} ({r.get('seconds')}s) {os.path.basename(r['src'])}", flush=True)
            if not r["ok"]:
                print("       error:", r.get("error"), flush=True)
    log_path = os.path.join(args.out_dir, "_convert_log.json")
    with open(log_path, "w") as f:
        json.dump(log, f, ensure_ascii=False, indent=1)
    print(f"\nTotal: {round(time.time()-t0,1)}s  OK={sum(1 for r in log if r['ok'])}/{len(log)}  log={log_path}")


if __name__ == "__main__":
    main()
