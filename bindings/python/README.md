# bloodread (Python wrapper)

Zero-dependency Python wrapper around the native `bloodread` binary (`PDF`, `DOCX`, `XLSX`, `PPTX`, `EPUB`, `HTML`, `CSV`, `TSV` → Markdown & JSON AST), plus optional LangChain and LlamaIndex page-level loaders.

## Install

```bash
pip install ./bindings/python
```

Point `bloodread` on your `PATH`, set `BLOODREAD_BIN=/path/to/bloodread`, or pass `binary=...`.

## Usage

```python
import bloodread

md = bloodread.read_markdown("report.pdf")
ast = bloodread.read_json("report.pdf")

# Optional RAG framework helpers (preserve page confidence & Tier-1 flags):
lc_docs = bloodread.load_langchain_docs("report.pdf")
li_docs = bloodread.load_llamaindex_docs("report.pdf")
```
