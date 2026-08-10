# `pdf2md-gui` consolidation

The standalone `zhuchichi56/pdf2md-gui` repository at commit
`7887c995bdb8dfee17313b1345889ef4d94ff19f` was consolidated here on
2026-08-10.

The preserved product behavior is:

- a Tk desktop entry point at `src/pdf2md_gui.py`;
- the `success/`, `empty/`, `error/`, and `_report.txt` batch layout;
- a Windows PyInstaller build and tagged-release workflow.

The old duplicate converter core was intentionally not copied. The GUI adapter
in `src/gui_batch.py` calls the same `src/pdf2md.py::convert_pdf` implementation
as the CLI, so fixes to extraction, tables, and OCR apply to both interfaces.
The original Git history remains recoverable from
[`zhuhe-archive/pdf2md-gui`](https://github.com/zhuhe-archive/pdf2md-gui).
Restore writes with `gh repo unarchive zhuhe-archive/pdf2md-gui --yes`.
