# cn-docs-to-markdown

> 一个把中文 PDF / DOC / DOCX / PPTX 批量转成 Markdown 的小工具——专为可研报告、政府文档、招标书这类常见中文办公文件设计。

## 这玩意能干嘛

- **PDF → md**：PyMuPDF 抽文字 + pdfplumber 抽真表格（带框线的）
- **DOC → md**：macOS textutil 转 docx，再 pandoc 转 md
  - 失败时（NTKO 等特殊 .doc）**用 olefile 直接扫二进制 UTF-16 救回来**（少见但有用）
- **DOCX → md**：pandoc，输出 GitHub-style markdown 表格
- **PPTX → md**：python-pptx，幻灯片标题、表格、备注全保留
- **扫描件 PDF → md**：可选启用 [RapidOCR](https://github.com/RapidAI/RapidOCR)（只要 14 MB 模型），中文识别精度 0.95+
- **批量并行**，纯文本输出，不嵌图，体积小

## 安装

```bash
# Python 3.9+
pip install -r requirements.txt

# macOS 用户：DOC 转换需要系统自带的 textutil（开箱即用）+ pandoc：
brew install pandoc
# 其他系统 DOC 支持有限，建议先把 .doc 用 Word/WPS 另存为 .docx 再用本工具
```

## 用法

**单文件：**
```bash
python src/pdf2md.py input.pdf output.md           # 普通 PDF
python src/pdf2md.py input.pdf output.md --ocr     # 扫描件 PDF
python src/office2md.py input.docx output.md       # DOC/DOCX/PPTX
```

**批量：**
```bash
python -m src.batch /path/to/docs /path/to/output --workers 8 --ocr
```

**图形界面：**
```bash
python src/pdf2md_gui.py
```

Windows 用户也可从 Releases 下载由 GitHub Actions 构建的单文件 GUI。
CLI 与 GUI 共用 `src/pdf2md.py` 转换核心；GUI 保留成功、需 OCR、错误三类
输出目录及总报告，并可勾选 RapidOCR。

`--ocr` 自动检测扫描页（无文字层）并跑 OCR，普通 PDF 不受影响。

## 实测结果

37 个中文可研报告（PDF/DOC/DOCX/PPTX 混合，总 470MB）：

| 指标 | 数值 |
|---|---|
| 转换成功率 | 37 / 37（100%）|
| 转换时间（M1 Pro, 8 进程） | ~6 分钟（含 87 页扫描件 OCR） |
| 输出体积 | 4.5 MB（zip 后 1.5 MB） |
| 总中文字数 | ~99 万字 |

### 跟其他工具对比

我顺手对比过几个流行方案，可作参考：

| 工具 | 总成功率 | 老 .doc | 扫描件 OCR | 笔记 |
|---|---|---|---|---|
| 本工具 | **37/37** | ✅ 11/11（含 2 个 NTKO 救援）| ✅ RapidOCR | — |
| microsoft/markitdown 0.1.6 | 25/37 | ❌ 1/11（其余 ImportError）| ❌ | docx/pptx 输出更整洁 |
| MinerU 3.x | 未测试 | n/a | ✅ | 模型 8-15 GB |

## 设计取舍

- **不识别公式**：可研报告里基本没公式，避免无脑装大模型
- **不嵌页面截图**：图片只会让 md 变巨大并污染文本流
- **不依赖云 API**：纯本地、纯离线、隐私安全
- **保留页码标识**：每页 `## 第 N 页`，方便对照原 PDF 复查

## 已知限制

- 横向 PDF 中含 20+ 列的窄列表格，数字可能粘连（无好办法）
- 加密 PDF 必须先解密
- 复杂 DOCX 表格（多级合并单元格）会退化为 HTML `<table>` 块
- DOC 支持依赖 macOS 的 textutil；Linux/Windows 上要自己装 LibreOffice 头或直接用 .docx

## 致谢

- [PyMuPDF](https://github.com/pymupdf/PyMuPDF) / [pdfplumber](https://github.com/jsvine/pdfplumber)
- [pandoc](https://pandoc.org/) / [python-pptx](https://github.com/scanny/python-pptx)
- [RapidOCR](https://github.com/RapidAI/RapidOCR)（中文 OCR 真·神器，模型小到离谱）
- [olefile](https://github.com/decalage2/olefile)（救特殊 .doc 的关键）

## License

MIT
