"""GUI-oriented batch adapter around the canonical PDF conversion core."""

from __future__ import annotations

import re
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from pdf2md import convert_pdf


@dataclass
class FileResult:
    pdf_path: Path
    md_path: Path | None = None
    status: str = "pending"
    error: str = ""
    pages_total: int = 0


@dataclass
class BatchResult:
    files: list[FileResult] = field(default_factory=list)

    @property
    def success(self) -> list[FileResult]:
        return [item for item in self.files if item.status == "success"]

    @property
    def empty(self) -> list[FileResult]:
        return [item for item in self.files if item.status == "empty"]

    @property
    def error(self) -> list[FileResult]:
        return [item for item in self.files if item.status == "error"]


ProgressCallback = Callable[[int, int, str], None]


def _has_document_text(markdown: str) -> bool:
    """Return whether a generated document contains content beyond scaffolding."""

    content = re.sub(r"<!--.*?-->", "", markdown, flags=re.DOTALL)
    content = re.sub(r"^#{1,2}\s+.*$", "", content, flags=re.MULTILINE)
    content = content.replace("---", "")
    return bool(content.strip())


def convert_one(pdf_path: Path, md_path: Path, ocr_engine=None) -> FileResult:
    """Convert one PDF through :mod:`pdf2md` and classify the GUI result."""

    result = FileResult(pdf_path=pdf_path)
    try:
        metadata = convert_pdf(str(pdf_path), str(md_path), ocr_engine=ocr_engine)
        result.pages_total = int(metadata["pages"])
        markdown = md_path.read_text(encoding="utf-8")
        if not _has_document_text(markdown):
            md_path.unlink(missing_ok=True)
            result.status = "empty"
            result.error = "PDF 中没有可提取的文字；请启用 OCR 或使用其他 OCR 工具。"
            return result
        result.md_path = md_path
        result.status = "success"
    except Exception as exc:  # noqa: BLE001 - report a per-file desktop conversion failure
        result.status = "error"
        result.error = f"{exc}"
    return result


def _make_ocr_engine(use_ocr: bool):
    if not use_ocr:
        return None
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def convert_folder(
    src_dir: Path,
    out_dir: Path,
    *,
    use_ocr: bool = False,
    progress_cb: ProgressCallback | None = None,
    cancel_flag: Callable[[], bool] | None = None,
) -> BatchResult:
    """Convert all PDFs recursively and write the legacy GUI report layout."""

    src_dir = Path(src_dir)
    out_dir = Path(out_dir)
    success_dir = out_dir / "success"
    empty_dir = out_dir / "empty"
    error_dir = out_dir / "error"
    for directory in (success_dir, empty_dir, error_dir):
        directory.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(path for path in src_dir.rglob("*.pdf") if path.is_file())
    batch = BatchResult()
    ocr_engine = _make_ocr_engine(use_ocr)
    total = len(pdfs)
    for index, pdf_path in enumerate(pdfs, 1):
        if cancel_flag and cancel_flag():
            break
        if progress_cb:
            progress_cb(index - 1, total, pdf_path.name)
        target = success_dir / f"{pdf_path.stem}.md"
        try:
            item = convert_one(pdf_path, target, ocr_engine=ocr_engine)
        except Exception as exc:  # noqa: BLE001 - keep the remaining desktop batch alive
            item = FileResult(
                pdf_path=pdf_path,
                status="error",
                error=f"未知错误: {exc}\n{traceback.format_exc()}",
            )
        batch.files.append(item)
        if item.status == "empty":
            (empty_dir / f"{pdf_path.stem}.txt").write_text(
                f"原 PDF: {pdf_path}\n\n{item.error}\n", encoding="utf-8"
            )
        elif item.status == "error":
            (error_dir / f"{pdf_path.stem}.txt").write_text(
                f"原 PDF: {pdf_path}\n\n错误: {item.error}\n", encoding="utf-8"
            )

    if progress_cb:
        progress_cb(len(batch.files), total, "")
    report = [
        "PDF -> Markdown 转换报告",
        "=" * 50,
        f"源目录: {src_dir}",
        f"输出目录: {out_dir}",
        "",
        f"发现文件: {total}",
        f"已处理: {len(batch.files)}",
        f"  - 成功: {len(batch.success)}",
        f"  - 无文字(需 OCR): {len(batch.empty)}",
        f"  - 错误: {len(batch.error)}",
        "",
    ]
    (out_dir / "_report.txt").write_text("\n".join(report), encoding="utf-8")
    return batch
