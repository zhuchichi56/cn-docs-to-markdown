"""Small Tk desktop frontend for the canonical PDF conversion core."""

from __future__ import annotations

import os
import sys
import threading
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from gui_batch import convert_folder

APP_TITLE = "中文文档转 Markdown"
WINDOW_SIZE = "640x460"


def open_folder(path: Path) -> None:
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            os.spawnlp(os.P_NOWAIT, "open", "open", str(path))
        else:
            os.spawnlp(os.P_NOWAIT, "xdg-open", "xdg-open", str(path))
    except Exception:  # noqa: BLE001 - opening the folder is optional UX
        return


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(APP_TITLE)
        root.geometry(WINDOW_SIZE)
        root.minsize(560, 400)
        self.src_var = tk.StringVar()
        self.out_var = tk.StringVar()
        self.ocr_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="就绪")
        self._cancel = False
        self._running = False
        self._build_ui()

    def _build_ui(self) -> None:
        pad = {"padx": 12, "pady": 6}
        tk.Label(
            self.root, text="PDF 批量转 Markdown", font=("Microsoft YaHei", 16, "bold")
        ).pack(**pad)
        tk.Label(
            self.root,
            text="选择 PDF 文件夹和输出位置，然后开始转换。扫描件可选 OCR。",
            fg="#555",
            font=("Microsoft YaHei", 10),
        ).pack(**pad)

        for label, variable, command in (
            ("输入文件夹:", self.src_var, self._pick_src),
            ("输出文件夹:", self.out_var, self._pick_out),
        ):
            row = tk.Frame(self.root)
            row.pack(fill="x", **pad)
            tk.Label(row, text=label, width=12, anchor="e").pack(side="left")
            tk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True, padx=4)
            tk.Button(row, text="选择...", command=command).pack(side="left")

        tk.Checkbutton(
            self.root,
            text="启用 RapidOCR（扫描件；首次运行可能较慢）",
            variable=self.ocr_var,
        ).pack(**pad)
        self.progress = ttk.Progressbar(self.root, length=400, mode="determinate")
        self.progress.pack(fill="x", **pad)
        tk.Label(self.root, textvariable=self.status_var, fg="#333", anchor="w").pack(
            fill="x", **pad
        )

        buttons = tk.Frame(self.root)
        buttons.pack(**pad)
        self.start_btn = tk.Button(
            buttons,
            text="开始转换",
            width=14,
            command=self._start,
            bg="#4CAF50",
            fg="white",
            font=("Microsoft YaHei", 11, "bold"),
        )
        self.start_btn.pack(side="left", padx=6)
        self.cancel_btn = tk.Button(
            buttons, text="取消", width=10, command=self._cancel_run, state="disabled"
        )
        self.cancel_btn.pack(side="left", padx=6)

    def _pick_src(self) -> None:
        directory = filedialog.askdirectory(title="选择装着 PDF 的文件夹")
        if directory:
            self.src_var.set(directory)
            if not self.out_var.get():
                self.out_var.set(str(Path(directory) / "_md"))

    def _pick_out(self) -> None:
        directory = filedialog.askdirectory(title="选择输出文件夹")
        if directory:
            self.out_var.set(directory)

    def _start(self) -> None:
        if self._running:
            return
        src = self.src_var.get().strip()
        out = self.out_var.get().strip() or str(Path(src) / "_md")
        if not src or not Path(src).is_dir():
            messagebox.showerror("出错", "请先选择有效的输入文件夹")
            return
        pdfs = list(Path(src).rglob("*.pdf"))
        if not pdfs:
            messagebox.showwarning("提示", f"在 {src} 里没找到 PDF 文件")
            return
        self.out_var.set(out)
        self._running = True
        self._cancel = False
        self.start_btn.config(state="disabled")
        self.cancel_btn.config(state="normal")
        self.progress.config(maximum=len(pdfs), value=0)
        worker = threading.Thread(
            target=self._run_worker,
            args=(Path(src), Path(out), self.ocr_var.get()),
            daemon=True,
        )
        worker.start()

    def _cancel_run(self) -> None:
        self._cancel = True
        self.status_var.set("正在取消...")

    def _run_worker(self, src: Path, out: Path, use_ocr: bool) -> None:
        try:
            batch = convert_folder(
                src,
                out,
                use_ocr=use_ocr,
                progress_cb=self._on_progress,
                cancel_flag=lambda: self._cancel,
            )
            self.root.after(0, self._on_done, batch, out)
        except Exception as exc:  # noqa: BLE001 - surface worker failures in the GUI
            self.root.after(0, self._on_error, f"{exc}\n{traceback.format_exc()}")

    def _on_progress(self, done: int, total: int, current: str) -> None:
        def update() -> None:
            self.progress.config(value=done, maximum=total)
            self.status_var.set(f"[{done}/{total}] {current[:50]}")

        self.root.after(0, update)

    def _on_done(self, batch, out: Path) -> None:
        self._running = False
        self.start_btn.config(state="normal")
        self.cancel_btn.config(state="disabled")
        summary = (
            f"成功: {len(batch.success)}\n需要 OCR: {len(batch.empty)}\n"
            f"出错: {len(batch.error)}\n\n报告: {out / '_report.txt'}"
        )
        self.status_var.set(f"完成：成功 {len(batch.success)}，需 OCR {len(batch.empty)}")
        if messagebox.askyesno("完成", summary + "\n\n是否打开输出文件夹？"):
            open_folder(out)

    def _on_error(self, error: str) -> None:
        self._running = False
        self.start_btn.config(state="normal")
        self.cancel_btn.config(state="disabled")
        self.status_var.set("出错")
        messagebox.showerror("出错", error[:1000])


def main() -> None:
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
