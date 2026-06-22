# 一个最小可运行的样例（无版权）

为避免提交真实业务文件的版权问题，本仓库不附带示例文档。

## 自己生成测试样本

如果你只是想验证脚本能跑：

```bash
# 拿任何一个公开的中文 PDF 试，比如：
curl -O https://www.gov.cn/zhengce/zhengceku/2023-08/22/5993477/files/4xxxxxx.pdf
python ../src/pdf2md.py 4xxxxxx.pdf out.md
cat out.md | head -30
```

## 期望输出格式

```markdown
# 文件名（自动从文件名生成）

<!-- source: input.pdf  pages: 87  scanned: False -->

---

## 第 1 页

正文段落 1...

正文段落 2...

**表 1-1:**

| 列1 | 列2 | 列3 |
| --- | --- | --- |
| ... | ... | ... |

---

## 第 2 页

...
```
