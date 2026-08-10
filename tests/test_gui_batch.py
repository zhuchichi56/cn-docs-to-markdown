import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import gui_batch


def test_convert_one_uses_canonical_core(tmp_path, monkeypatch):
    source = tmp_path / "input.pdf"
    source.write_bytes(b"fixture")
    target = tmp_path / "output.md"

    def fake_convert(pdf_path, md_path, ocr_engine=None):
        assert pdf_path == str(source)
        assert ocr_engine == "ocr"
        Path(md_path).write_text("# input\n\n## 第 1 页\n\n正文", encoding="utf-8")
        return {"pages": 1, "scanned": False}

    monkeypatch.setattr(gui_batch, "convert_pdf", fake_convert)
    result = gui_batch.convert_one(source, target, ocr_engine="ocr")
    assert result.status == "success"
    assert result.md_path == target
    assert result.pages_total == 1


def test_convert_folder_keeps_empty_and_error_evidence(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    for name in ("good.pdf", "empty.pdf", "bad.pdf"):
        (source / name).write_bytes(b"fixture")

    def fake_convert_one(pdf_path, md_path, ocr_engine=None):
        if pdf_path.name == "good.pdf":
            md_path.write_text("正文", encoding="utf-8")
            return gui_batch.FileResult(pdf_path, md_path, "success", pages_total=1)
        if pdf_path.name == "empty.pdf":
            return gui_batch.FileResult(pdf_path, status="empty", error="needs OCR")
        return gui_batch.FileResult(pdf_path, status="error", error="broken")

    monkeypatch.setattr(gui_batch, "convert_one", fake_convert_one)
    result = gui_batch.convert_folder(source, tmp_path / "out")
    assert [len(result.success), len(result.empty), len(result.error)] == [1, 1, 1]
    assert (tmp_path / "out/empty/empty.txt").exists()
    assert (tmp_path / "out/error/bad.txt").exists()
    assert "已处理: 3" in (tmp_path / "out/_report.txt").read_text(encoding="utf-8")
