<p align="center">
  <img src="docs/assets/banner.png" alt="bloodread — Sub-MB Universal Document to Markdown &amp; JSON AST Engine" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/iam-saiteja/Blood-Read/actions/workflows/ci.yml"><img src="https://github.com/iam-saiteja/Blood-Read/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/iam-saiteja/Blood-Read/releases/latest"><img src="https://img.shields.io/github/v/release/iam-saiteja/Blood-Read?color=e11d48" alt="Release"></a>
  <img src="https://img.shields.io/badge/Blood-0.0.26-be123c" alt="Blood 0.0.26">
  <img src="https://img.shields.io/badge/Wasm-120.0%20KB%20gz%20·%200%20imports-0f766e" alt="Wasm">
  <img src="https://img.shields.io/badge/formats-8-334155" alt="8 Formats">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2563eb" alt="MIT License"></a>
</p>

**`bloodread`** is a minimal, zero-dependency document-to-Markdown and JSON AST engine written in **Blood**. It parses **`PDF`**, **`DOCX`**, **`XLSX`**, **`PPTX`**, **`EPUB`**, **`HTML`**, **`CSV`**, and **`TSV`** into GitHub-flavored Markdown (with HTML `<table>` `colspan`/`rowspan` for merged cells) or a canonical JSON AST with **100% per-block bounding boxes** — from a single sub-megabyte native binary or a zero-import WebAssembly module.

- **Zero runtime dependencies:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Sub-megabyte footprint:** `440.8 KB` (`--opt z`) / `703.5 KB` (`--opt 3`) stripped native binary, and `340.1 KB` raw / `120.0 KB` gzip-9 freestanding **Wasm** with zero imports.
- **Bounded memory & fast startup:** `9.01–10.00 MB` peak RSS across 200 real-world PDFs (`2.47 MB` on a 500-row sparse `XFD` XLSX), `O(n)` streaming scanners, and reusable deflate buffers.
- **RAG & agent ready:** per-page `confidence`, structured `flags`, loud `stderr` warnings on problematic inputs, `100%` JSON `bbox`, opt-in `--styles` (`**bold**` / `*italic*`), and a stdio **JSON-RPC 2.0 MCP server** (`bloodread --mcp`).

<p align="center">
  <a href="#quick-start">Quick Start</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#known-limits">Known Limits</a> ·
  <a href="#building--reproducing">Reproducing</a> ·
  <a href="#version-history">History</a>
</p>

---

## At a Glance (`v0.4.1`)

| Metric | Measured Result | Evidence |
|---|---|---|
| **Native binary (stripped)** | **`440.8 KB`** (`--opt z`) / **`703.5 KB`** (`--opt 3 --lto full`) | [verify_v041.json](bench/evidence/verify_v041.json) |
| **WebAssembly (`wasm32-unknown`)** | **`340.1 KB` raw / `120.0 KB` gzip-9** (`0` imports) | [verify_v041.json](bench/evidence/verify_v041.json) |
| **Peak RSS (200 PDFs)** | **`9.01 MB`** (`--opt 3`) / **`10.00 MB`** (`--opt z`) | [verify_v041.json](bench/evidence/verify_v041.json) |
| **Cold CLI speed (1,220 PDFs)** | **`4.075s` total** (`2.61×` vs warm `pymupdf`, `5.88×` vs warm `pdf_oxide` MD) | [pdf_oxide_style_results.json](bench/pdf_oxide_style_results.json) |
| **Multi-format (114 files, 8 formats)** | **`113/114` OK (`1.49s` idle)** · `11.9×` faster than warm `markitdown[all]` | [multiformat_results_all.json](bench/multiformat_results_all.json) |
| **`ParseBench v1` Tables (503 PDFs)** | **`41.53%` all** (`47.32%` non-empty, `0` parse errors) | [pb_v1_core_tables_v041_fixed.json](bench/evidence/pb_v1_core_tables_v041_fixed.json) |
| **`opendataloader-bench` (200 PDFs)** | **`0.8609` overall** (`NID 0.9090`, `TEDS 0.7429`, `MHS 0.7705`, `0.789s`) | [odl_v041_evaluation.json](bench/evidence/odl_v041_evaluation.json) |
| **Unit & regression tests** | **`31/31` passed** (`ASCII85`/`LZW`, encrypted/unmapped flags, sparse `XFD` XLSX) | [tests/](tests/) |

---

## Quick Start

### CLI & MCP Server

Grab prebuilt binaries from [Releases](https://github.com/iam-saiteja/Blood-Read/releases/latest), or [build from source](#building--reproducing).

```bash
# Parse any supported format to Markdown (stdout)
bloodread report.pdf
bloodread deck.pptx
bloodread sheet.xlsx
bloodread book.epub

# Opt-in inline **bold** and *italic* Markdown
bloodread --styles report.pdf

# Canonical JSON AST (100% per-block bbox [x0,y0,x1,y1], confidence, flags, HTML table spans)
bloodread --json report.pdf

# Stdio JSON-RPC 2.0 MCP server
bloodread --mcp
```

### Language Bindings (`bindings/`)

| Language | Path | Mechanism | Status |
|---|---|---|---|
| **Python** *(+ LangChain / LlamaIndex loaders)* | [bindings/python/](bindings/python/) | Zero-dep CLI wrapper (`BLOODREAD_BIN` / `PATH`) | Tested (`python3`) |
| **Node / Bun / TS / Edge / Browser** | [bindings/node/](bindings/node/) | Zero-import `bloodread_lib.wasm` (`blood_alloc` / `blood_free`) | Tested (`node v22.22.2`, `bun 1.3.1`) |
| **Rust** | [bindings/rust/](bindings/rust/) | Zero-dep safe crate wrapping CLI | Compile-checked (`rustc --edition=2021`) |
| **Go** | [bindings/go/](bindings/go/) | Zero-dep, CGo-free `os/exec` wrapper | *Not locally tested (`go` unavailable)* |

### Optional Flagged-Page Hook

`bloodread` flags raster scans, empty pages, unmapped fonts, garbled CMaps, encrypted files, and unsupported filters automatically (`confidence` + `flags`). If your pipeline needs OCR or a VLM for flagged pages only, see the standalone zero-dep example in [examples/tier1_escalate.py](examples/tier1_escalate.py):

```bash
python3 examples/tier1_escalate.py report.pdf --dry-run
python3 examples/tier1_escalate.py report.pdf --cmd "tesseract-page {input} {page}"
```

---

## Architecture

Every input format flows through zero-copy streaming scanners into one flat `Document -> Page -> Block` AST (`src/ast.blood`). For PDFs, `bloodread` parses objects/XRefs, `/ToUnicode` CMaps, content streams (`FlateDecode`, `ASCII85Decode`, `ASCIIHexDecode`, `LZWDecode`, and chained `/Filter` arrays), vector rules, and `/CropBox` clipping — then runs H-then-V XY-cut reading-order reconstruction, collinear rule-merging table detection (`colspan`/`rowspan`, booktabs, and borderless aligned rows), and font-aware heading/list/hyphen-dewrap reconstruction.

```mermaid
flowchart TD
    subgraph Formats["Format Parsers (Pure Blood)"]
        PDF["src/pdf/*\nObj/XRef, Filters, CMap,\nXY-cut + Table Solver"]
        OOXML["src/formats/office.blood\nDOCX, PPTX, XLSX\n(+ sparse cols, gridSpan/vMerge)"]
        EPUB["src/formats/epub.blood\ncontainer.xml → OPF spine"]
        HTML["src/formats/html.blood\nStreaming HTML\n(+ colspan/rowspan)"]
        CSV["src/formats/csv.blood\nRFC 4180 CSV / TSV"]
    end

    ZIP["src/core/zip.blood\nstd.compress.deflate\n(reusable InflateScratch)"]
    XML["src/core/xml.blood\nZero-copy pull scanner"]

    OOXML --> ZIP --> XML
    EPUB --> ZIP
    EPUB --> HTML
    HTML --> XML

    PDF --> AST["src/ast.blood\nCanonical Document AST\n(+ 100% bbox & flags)"]
    XML --> AST
    CSV --> AST

    AST --> MD["src/render.blood\nMarkdown / HTML span tables\n(+ opt-in --styles)"]
    AST --> JSON["src/render.blood\nCanonical JSON AST"]
    AST --> MCP["src/mcp.blood\nJSON-RPC 2.0 MCP Server"]
```

---

## Benchmarks

Document parsers fall into two separate segments:
- **Lightweight, deterministic, zero-ML engines** *(this project)* — local CPU libraries with no neural weights or API calls.
- **Heavy ML / VLM / commercial OCR pipelines** — multi-GB neural weights or paid APIs handling scans, charts, handwriting, and schema extraction.

---

### 1. Real-World PDF Speed & Reliability (**1,220 PDFs**)

Measured using alternating execution order per document (best-of-3 on the 200-PDF and 400-page suites; best-of-1 on the 1,011 enterprise PDFs). **`Pass%` means exit code `0` with no crash or hang** *(distinct from non-empty text — e.g. encrypted PDFs exit `0` with `0` blocks and a loud `stderr` warning + `encrypted` flag)*. `bloodread` runs **cold CLI per document** (OS spawn + file I/O + layout + tables + Markdown); competitors run **warmed in-process**. Raw JSON: [bench/pdf_oxide_style_results.json](bench/pdf_oxide_style_results.json).

![Real-World PDF Latency across 1,220 PDFs](docs/assets/oxide_style_speed.png)

#### `opendataloader-bench` (200 PDFs, best-of-3)

| Engine | Core / Mode | Pass% | Total | Mean ms | p50 ms | p95 ms | p99 ms | Max ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`bloodread v0.3.0`** | **Blood (cold CLI, Markdown)** | **`100.0%`** | **`0.473s`** | **`2.36`** | **`2.01`** | **`2.96`** | **`3.63`** | **`55.12`** |
| `pypdfium2` | C++ / PDFium (warm text) | `100.0%` | `0.884s` | `4.42` | `3.78` | `6.78` | `11.30` | `88.71` |
| `pymupdf` | C / MuPDF (warm text) | `100.0%` | `1.149s` | `5.75` | `5.04` | `9.60` | `12.01` | `103.38` |
| `pdf_oxide` | Rust (warm text) | `100.0%` | `1.378s` | `6.89` | `6.11` | `12.90` | `21.58` | `64.94` |
| `pdf_oxide` | Rust (warm Markdown) | `100.0%` | `1.844s` | `9.22` | `7.76` | `16.28` | `25.33` | `140.23` |
| `pypdf` | Python (warm text) | `100.0%` | `7.318s` | `36.59` | `22.67` | `54.31` | `82.59` | `2,075.28` |

#### 9-PDF Suite (**400 pages**, best-of-3)

| Engine | Core / Mode | Pass% | Total | Mean ms | p50 ms | p95 ms | p99 ms | Max ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`bloodread v0.3.0`** | **Blood (cold CLI, Markdown)** | **`100.0%`** | **`0.318s`** | **`35.29`** | **`16.23`** | **`109.77`** | **`130.05`** | **`135.12`** |
| `pypdfium2` | C++ / PDFium (warm text) | `100.0%` | `1.162s` | `129.16` | `65.80` | `398.03` | `475.03` | `494.28` |
| `pymupdf` | C / MuPDF (warm text) | `100.0%` | `1.385s` | `153.85` | `77.18` | `404.76` | `462.37` | `476.77` |
| `pdf_oxide` | Rust (warm text) | `100.0%` | `3.617s` | `401.93` | `259.62` | `1,113.85` | `1,306.93` | `1,355.20` |
| `pdf_oxide` | Rust (warm Markdown) | `100.0%` | `4.866s` | `540.65` | `298.17` | `1,456.56` | `1,731.20` | `1,799.86` |
| `pypdf` | Python (warm text) | `100.0%` | `16.956s` | `1,883.97` | `852.03` | `6,698.11` | `8,841.04` | `9,376.78` |

#### `ParseBench v1` (1,011 enterprise PDFs, best-of-1)

| Engine | Core / Mode | Pass% | Total | Mean ms | p50 ms | p95 ms | p99 ms | Max ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`bloodread v0.3.0`** | **Blood (cold CLI, Markdown)** | **`100.0%`** | **`3.284s`** | **`3.25`** | **`2.91`** | **`5.59`** | **`9.64`** | **`30.62`** |
| `pymupdf` | C / MuPDF (warm text) | `100.0%` | `8.120s` | `8.03` | `6.68` | `16.98` | `30.84` | `127.02` |
| `pdf_oxide` | Rust (warm text) | `100.0%` | `12.811s` | `12.67` | `9.23` | `33.20` | `71.11` | `273.19` |
| `pdf_oxide` | Rust (warm Markdown) | `100.0%` | `17.244s` | `17.06` | `12.29` | `42.90` | `100.56` | `490.01` |

Across all **1,220 real-world PDFs**: **`4.075s`** cold CLI vs **`10.654s`** warm `pymupdf` (`2.61×` faster; `1,140/1,220` wins) and **`23.954s`** warm `pdf_oxide` Markdown (`5.88×` faster; `1,101/1,220` wins).

---

### 2. Footprint & Peak Memory

![Footprint and Peak Memory Comparison](docs/assets/footprint_ram.png)

| Artifact / Library | Size on Disk / Install | Peak RSS |
|---|---|---|
| **`bloodread_lib.wasm`** (freestanding, 0 imports) | **`120.0 KB` gzip-9** (`340.1 KB` raw) | — |
| **`bloodread --opt z`** (native stripped, 8 formats + MCP) | **`440.8 KB`** (`451,328 B`) | **`10.00 MB`** *(peak / 200 PDFs)* |
| **`bloodread --opt 3 --lto full`** (native stripped, fastest) | **`703.5 KB`** (`720,432 B`) | **`9.01 MB`** *(peak / 200 PDFs)* |
| `edgeparse` *(reported)* | `~15 MB` single binary | Very low |
| `pdf_oxide` *(measured wheel)* | `63.2 MB` | `42.47 MB` *(4.3 MB PDF)* |
| `pymupdf4llm` *(measured)* | `118.0 MB` + `numpy`/`onnxruntime` | `265.02 MB` *(4.3 MB PDF)* |
| `markitdown[all]` venv *(measured `site-packages`)* | `1.1 GB` *(with eval deps)* | `115.72 MB` *(4.3 MB PDF, `[pdf]`)* |
| ML parsers (`docling` / `marker`, reported) | `~2–6 GB+` | `8–16 GB+` |

---

### 3. Multi-Format Coverage (**114 Files, 8 Formats**)

Corpus: `Unstructured-IO/unstructured/example-docs`. Compared against warm in-process `markitdown[all]`. `OK` counts exit-`0` runs (see footnotes). Raw JSON: [bench/multiformat_results_all.json](bench/multiformat_results_all.json).

![Multi-Format Benchmark: 114 files across 8 formats](docs/assets/multiformat_bench.png)

| Format | Files | `bloodread` OK | `markitdown[all]` OK | `bloodread` ms *(cold)* | `markitdown[all]` ms *(warm)* | Speedup *(common OK)* | `bloodread` tbl | `markitdown` tbl |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `CSV` | 10 | **10/10** | **10/10** | `435.4 ms` | **`123.4 ms`** | `0.3×` | 10 | 10 |
| `DOCX` | 20 | **20/20** | **20/20** | **`1,188.2 ms`** | `16,371.0 ms` | **`13.8×`** | 15 | 15 |
| `EPUB` | 3 | **3/3** | **3/3** | **`277.9 ms`** | `450.1 ms` | **`1.6×`** | 22 | 22 |
| `HTML` | 17 | **17/17** | **17/17** | **`850.9 ms`** | `9,584.1 ms` | **`11.3×`** | 523 | 281 |
| `PDF` | 41 | **41/41†** | 37/41 | **`3,130.7 ms`** | `43,800.4 ms` | **`18.6×`** | 667 | 1,903‡ |
| `PPTX` | 12 | **12/12** | **12/12** | **`619.4 ms`** | `2,668.0 ms` | **`4.3×`** | 11 | 11 |
| `TSV` | 2 | **2/2** | **2/2** | `42.6 ms` | **`11.6 ms`** | `0.3×` | 2 | 0 |
| `XLSX` | 9 | **8/9§** | **8/9§** | **`441.8 ms`** | `880.4 ms` | **`2.0×`** | 13 | 13 |
| **Total** | **114** | **113/114 (99.1%)** | **109/114 (95.6%)** | **`6,208.4 ms`** | **`73,889.0 ms`** | **`11.9×`** *(109 common)* | **1,263** | 2,245 |

*`§` Both refused encrypted `password_protected.xlsx`. `†` Encrypted `pdf/password.pdf` and `pdf/copy-protected.pdf` exit `0` with `0` blocks and emit loud `stderr` warnings + `flags: ["encrypted"]` (`v0.4.1`). `markitdown[all]` failed 4 PDFs (`DA-619p.pdf`, `invalid-pdf-structure-pdfminer-entire-doc.pdf`, `password.pdf`, `pdf-bad-color-space.pdf`). `‡` `markitdown` over-segments PDF layouts into extra `| --- |` lines. Idle `bloodread v0.4.1` parsed all 114 files in **`1.49s`**.*

---

### 4. `ParseBench v1` — Open-Source Local Parsers

Evaluated with `run-llama/ParseBench`'s unmodified deterministic evaluators (`TEDSMetric` + `numba`, `create_test_rule`). Never iterated on during layout development — all 1,010 PDFs parsed cold in **`6.58s` (`6.52 ms/PDF`), `0` errors** (`164` / `16.2%` are scanned `<20`-char pages). Proof: [pb_v1_core_tables_v041_fixed.json](bench/evidence/pb_v1_core_tables_v041_fixed.json) & [parsebench_v1_results.json](bench/parsebench_v1_results.json).

| Engine *(OS – Local)* | Tables (`TEDS`) | Content Faithfulness | Semantic Formatting | Charts | Visual Grounding |
|---|---:|---:|---:|---:|---:|
| **`bloodread v0.4.1`** *(opt-in `--styles`)* | **`41.53%`** *(non-empty: `47.32%`, struct: `46.52%`)* | `61.63%` *(partial 200/506 alpha; `71.0%` non-empty)*† | `23.82%` *(non-empty: `29.17%`; default: `18.30%`)* | N/A | `100%` JSON `bbox` *(unscored)* |
| `PyMuPDF4LLM` | `56.93%` | **`75.25%`** | **`56.66%`** | `1.63%` | **`61.09%`** |
| `Warp Ingest` | **`57.50%`** | `72.24%` | `42.94%` | `2.45%` | `21.50%` |
| `LiteParse (no OCR)` | `42.4%` | `70.0%` | `38.5%` | `1.8%` | `31.8%` |
| `OpenDataLoader` | `35.18%` | `66.06%` | `34.07%` | `0.92%` | `10.77%` |
| `pdf-inspector` | `26.64%` | `56.06%` | `35.07%` | `5.29%` | `9.91%` |
| `MarkItDown` | `15.77%` | `64.54%` | `0.91%` | `2.02%` | `9.90%` |
| `PyMuPDF (HTML)` | `0.00%` | `55.63%` | `18.26%` | `0.00%` | `9.20%` |
| `PyMuPDF (Text)` | `0.00%` | `68.28%` | `0.95%` | `0.00%` | `10.86%` |
| `pypdf` | `0.00%` | `62.50%` | `0.91%` | `0.00%` | `10.92%` |

*Notes: `Tables` was re-scored after fixing a placeholder bug in [bench/run_parsebench_v1.py](bench/run_parsebench_v1.py) (`__RAW_TBL_0__` had been mangled to `<strong>` by Python `markdown`, dropping HTML span tables): `466/503` scored, `37` timeouts, `0` parse errors (`33.79% → 41.53%`). `†` Content Faithfulness (`141,322` rules) stopped early on Python `re.findall` backtracking; two independent slices converged at `~71.0%` non-empty.*

---

### 5. `opendataloader-bench` (200 PDFs, 16-Engine Comparison)

> *Evaluated with the exact official `evaluator.py` (`NID` on 200 docs, `TEDS` on 42 docs, `MHS` on 107 docs) from `opendataloader-project/opendataloader-bench` (Apache-2.0). Layout heuristics were developed and iterated alongside this 200-PDF corpus with no document-specific special cases; see **`ParseBench v1` above** for out-of-sample results across 1,010 separate PDFs. Raw proof: [odl_v041_evaluation.json](bench/evidence/odl_v041_evaluation.json) & [odl_v041_evaluation.csv](bench/evidence/odl_v041_evaluation.csv).*

![opendataloader-bench 200 PDFs Overall Accuracy](docs/assets/leaderboard_overall.png)

![Pareto Frontier: Speed vs Accuracy on 200 PDFs](docs/assets/speed_vs_score.png)

| # | Engine | Segment | Overall | NID (200) | TEDS (42) | MHS (107) | Total 200-PDF s | s/page |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `opendataloader-hybrid` | ML / Hybrid | `0.9066` | `0.9337` | `0.9276` | `0.8208` | `92.55s` | `0.4627` |
| 2 | `nutrient` *(Commercial)* | Commercial SDK | `0.8851` | `0.9250` | `0.7081` | `0.8190` | `1.67s` | `0.0083` |
| 3 | `docling` | ML (Multi-GB) | `0.8817` | `0.8984` | `0.8871` | `0.8240` | `152.44s` | `0.7622` |
| 4 | `opendataloader-hybrid-hydrogen` | ML / Hybrid | `0.8768` | `0.9260` | `0.7958` | `0.7685` | `1,013.58s` | `5.0679` |
| **5** | **`bloodread v0.4.1` (cold)** | **Lightweight (`703.5 KB`, 0 deps)** | **`0.8609`** | **`0.9090`** | **`0.7429`** | **`0.7705`** | **`0.789s`** | **`0.0039`** |
| 6 | `marker` | ML (Multi-GB) | `0.8608` | `0.8897` | `0.8076` | `0.7956` | `10,786.44s` | `53.9322` |
| 7 | `opendataloader-hybrid-helium` | ML / Hybrid | `0.8451` | `0.8789` | `0.8068` | `0.7549` | `1,724.00s` | `8.6200` |
| 8 | `unstructured-hires` | ML | `0.8414` | `0.9038` | `0.5883` | `0.7486` | `601.62s` | `3.0081` |
| 9 | `edgeparse` | Lightweight | `0.8370` | `0.8938` | `0.7174` | `0.7061` | `7.26s` | `0.0363` |
| 10 | `opendataloader` *(local)* | Lightweight (JVM) | `0.8312` | `0.9023` | `0.4887` | `0.7395` | `3.00s` | `0.0150` |
| 11 | `mineru` | ML (Multi-GB) | `0.8311` | `0.8574` | `0.8730` | `0.7430` | `1,192.30s` | `5.9615` |
| 12 | `pdf_oxide` *(warm py)* | Lightweight (Rust) | `0.7726` | `0.9168` | `0.5337` | `0.4608` | `2.31s` | `0.0116` |
| 13 | `pymupdf4llm` | Lightweight (C/Py) | `0.7316` | `0.8851` | `0.4010` | `0.4122` | `18.17s` | `0.0909` |
| 14 | `unstructured` | Lightweight | `0.6858` | `0.8818` | `0.0000` | `0.3877` | `15.46s` | `0.0773` |
| 15 | `markitdown` | Lightweight | `0.5885` | `0.8437` | `0.2729` | `0.0000` | `22.79s` | `0.1140` |
| 16 | `liteparse` | Lightweight | `0.5756` | `0.8660` | `0.0000` | `0.0000` | `212.12s` | `1.0606` |

- **`#5 / 16` overall (`0.860897` vs `#6` `marker` `0.860836` — effectively tied at `+0.00006` with a tiny fraction of the size and runtime), `#4 / 16` on `NID` (`0.9090`), `#1 / 16` on speed (`0.789s` cold CLI), and `#1` among lightweight zero-ML engines on this benchmark.**
- Adjacent leaderboard snapshots (`ParseBench v1` 158 rows, `ParseBench v2` 69 rows, `ExtractBench` 76 rows, `RD-TableBench`) live in [bench/extra_leaderboards.json](bench/extra_leaderboards.json), with scope notes in [bench/extra_benchmarks.json](bench/extra_benchmarks.json).

---

### 6. 9-PDF PyMuPDF-similarity Regression Suite (**400 Pages**)

9 long PDFs (`BERT`, `DeepSeek-R1 2025`, `FlashAttention`, `GPT-2`, `ResNet`, `IRS 1040`, `IRS W-4`, `NIST CSF 2.0`, `RFC 9110`). Measures **normalized text similarity to PyMuPDF** (not ground-truth correctness). `v0.4.1`: **`788.9 ms` (`1.97 ms/page`)**, `mean_sim_pymupdf_raw = 0.872`, `mean_sim_pymupdf_html_stripped = 0.789`, **`0` replacement chars (``)**. Raw JSON: [bench/holdout_results.json](bench/holdout_results.json).

![9-PDF PyMuPDF-similarity Regression Suite on 400 pages](docs/assets/holdout_generalization.png)

---

## Known Limits

- **Encrypted PDFs (RC4 / AES-128 / AES-256, including empty-password files):** flagged `encrypted` (`confidence: 0`) with a loud `stderr` warning; decryption is not supported in the core binary.
- **Non-Latin CID / Type0 fonts without `/ToUnicode`** *(e.g. Japanese / CJK)*: flagged `unmapped_font` + `garbled_cmap` (`confidence <= 25`) with a `stderr` warning. Multi-MB Adobe CID→Unicode tables are intentionally excluded from the sub-MB core.
- **Unsupported PDF stream filters:** flagged `unsupported_filter` (`confidence: 10`) with a `stderr` warning. Supported: `FlateDecode`, `ASCII85Decode`, `ASCIIHexDecode`, `LZWDecode`, and chained `/Filter` arrays (including ReportLab's default `[/ASCII85Decode /FlateDecode]`).
- **Sparse XLSX safety caps:** columns are sparsely projected (a cell at `XFD1` produces a 2-column table, not 16,384 empty columns) and capped at `MAX_XLSX_COLS = 1024`, `MAX_XLSX_CELLS = 200,000` (flagged `truncated`, `confidence: 70`, with a `stderr` warning).
- **Borderless tables, scans, charts, and forms:** born-digital document engine only — no neural OCR, chart-to-data VLM, or schema extraction.

---

## Building & Reproducing

Requires [Blood 0.0.26](https://github.com/anomalyco/blood).

```bash
# Type-check and run all 31 unit/regression tests
blood check && blood test

# Native stripped binaries
blood build --opt z --lto full -o dist/bloodread-optz && strip dist/bloodread-optz
blood build --opt 3 --lto full -o dist/bloodread-opt3 && strip dist/bloodread-opt3

# Freestanding zero-import WebAssembly module
blood build --emit cdylib --target wasm32-unknown --opt z -o dist/bloodread_lib.wasm
```

Reproduce every reported benchmark:

```bash
# 1. Official 200-PDF opendataloader-bench (invokes unmodified src/evaluator.py)
git clone --depth 1 https://github.com/opendataloader-project/opendataloader-bench /tmp/odl-bench
python bench/run_odl_bench.py --bloodread dist/bloodread-opt3 --odl-dir /tmp/odl-bench --out-dir /tmp/odl_runs --engine bloodread-v041

# 2. ParseBench v1 deterministic evaluators (Tables + Formatting)
python bench/run_parsebench_v1.py --bloodread dist/bloodread-opt3 --pb-repo /path/to/ParseBench --pb-data /path/to/llamaindex-ParseBench --dimensions tables,formatting --styles --out-json bench/parsebench_v1_results.json

# 3. 9-PDF similarity suite, 1,220-PDF speed, 114-file multi-format & charts
python bench/run_holdout_bench.py --bloodread dist/bloodread-opt3 --pdf-dir /path/to/holdout_pdfs --out-json bench/holdout_v041.json
python bench/pdf_oxide_style_bench.py
python bench/run_multiformat_bench.py dist/bloodread-opt3 /path/to/unstructured/example-docs bench/multiformat_results_all.json
python bench/generate_charts.py
```

---

## Version History

| Version | Highlights | Key Verified Metrics |
|---|---|---|
| **`v0.4.1`** | **Audit hardening: `ASCII85Decode` + `LZWDecode` + chained `/Filter` arrays (ReportLab), loud `stderr` warnings & flags, sparse XLSX `XFD` cap** | **`31/31` tests, `440.8 / 703.5 KB` native, `120.0 KB` gz Wasm, `ParseBench v1` Tables `41.53%`, `0.8609` ODL** |
| `v0.4.0` | 100% per-block JSON `bbox` (`2,916/2,916`), italic detection + opt-in `--styles` | `0.860897`, peak RSS `8.77 / 8.90 MB`, Formatting `18.30% → 23.82%` |
| `v0.3.0` | Universal `colspan`/`rowspan` HTML tables, bindings, CI/CD, 1,220-PDF & 114-file suites | `0.860897`, `0.666s` cold CLI, `113/114` multi-format |
| `v0.2.2` | `any_out` fast-check before `/CropBox` clone, short-label space restoration | LLaMA allocs `-8.7%`, `0.8606` |
| `v0.2.1` | Language-agnostic drop-cap rule, lone-bullet merge, `[RFCxxxx]` guard, 2-tier `TJ` split | 400p `sim_pymupdf 0.880 → 0.882`, `0.8605` |
| `v0.2.0` | `/CropBox` clipping, `gap_factor=0.58`, caption split, chart reject, bold headings, un-ruled headers | `0.8165 → 0.8618` (`NID 0.9098`, `TEDS 0.7382`) |
| `v0.1.0` | Indirect `/Contents`, collinear H/V rule merge, borderless solver, indirect `/Widths`, H-then-V XY-cut | `opendataloader-bench`: `0.7103 → 0.8165` (`#11/16`) |

*Deferred core size/speed ideas (replacing generic `sort_by`, `--pgo`, `--batch`, `wasm-opt`): [docs/CORE_OPT_NOTES.md](docs/CORE_OPT_NOTES.md).*

---

## License

[MIT](LICENSE) © 2026 Thanniru Sai Teja. Use, modify, and build commercial products freely with attribution.
