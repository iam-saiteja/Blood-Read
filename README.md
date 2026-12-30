# bloodread

A minimal, zero-dependency, universal **document → Markdown & JSON AST** engine written in **Blood**.

`bloodread` converts **`PDF`**, **`DOCX`**, **`XLSX`**, **`PPTX`**, **`EPUB`**, **`HTML`**, **`CSV`**, and **`TSV`** into clean GitHub-flavored Markdown (with HTML `<table>` `colspan`/`rowspan` when merged cells exist) or a canonical JSON AST with **100% per-block bounding boxes** — from a single native binary or a zero-import WebAssembly module.

- **Zero runtime dependencies:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Sub-megabyte footprint (`v0.4.1`):** **`440.8 KB`** (`--opt z`) / **`703.5 KB`** (`--opt 3 --lto full`) stripped native binary, and **`340.1 KB` raw / `120.0 KB` gzip-9** freestanding **WebAssembly (`.wasm`)** with **zero imports**.
- **Low bounded memory:** **`9.01 MB`** (`--opt 3`) / **`10.00 MB`** (`--opt z`) peak RSS across 200 real-world PDFs (`2.47 MB` on a 500-row sparse `XFD` XLSX); single-pass `O(n)` streaming scanners, `O(n log n)` layout/table solving, reusable `InflateScratch` deflate buffers, sparse XLSX column projection, and bounded extraction caps.
- **Loud failure signaling for RAG pipelines:** per-page `confidence` scores, structured routing `flags` (`encrypted`, `unsupported_filter`, `unmapped_font`, `garbled_cmap`, `scanned`, `empty`, `complex_table`, `truncated`), and explicit `stderr` warnings so pipelines never silently index junk. Plus **`100%` per-block JSON `bbox: [x0, y0, x1, y1]`**, opt-in `--styles` (`**bold**` / `*italic*`), and a stdio **JSON-RPC 2.0 MCP server** (`bloodread --mcp`).
- **Bindings included:** Python (+ LangChain / LlamaIndex loaders), Node / Bun / Browser (Wasm), Rust, and Go.

### Known Limits (Read Before Deploying in Production)

- **Encrypted PDFs (RC4 / AES-128 / AES-256, including empty-password files):** detected and flagged `encrypted` (`confidence: 0`) with a loud `stderr` warning; decryption is **not yet supported** (empty-password decryption is the next planned item).
- **Non-Latin CID / Type0 fonts without `/ToUnicode`** *(e.g. Japanese / CJK PDFs)*: detected and flagged `unmapped_font` + `garbled_cmap` (`confidence <= 25`) with a loud `stderr` warning. Adobe CID→Unicode mapping tables are not bundled in the sub-MB core.
- **Unsupported PDF stream filters:** flagged `unsupported_filter` (`confidence: 10`) with a loud `stderr` warning. `v0.4.1` supports `FlateDecode`, `ASCII85Decode`, `ASCIIHexDecode`, `LZWDecode`, and chained `/Filter` arrays (including ReportLab's default `[/ASCII85Decode /FlateDecode]`).
- **Sparse XLSX safety caps:** columns are sparsely projected (a cell at `XFD1` produces a 2-column table, not 16,384 empty columns) and hard-capped at `MAX_XLSX_COLS = 1024` and `MAX_XLSX_CELLS = 200,000` (flagged `truncated`, `confidence: 70`, with a `stderr` warning).
- **Benchmark honesty:** `opendataloader-bench` (`0.8609`) was **iteratively tuned** against those 200 PDFs (`0.7103 → 0.8609`) and is effectively **tied with `marker` (`0.8608`, `+0.00006` gap)** — not a claim of beating it. **`ParseBench v1`** (shown first below) is a stronger generalization signal: `bloodread` scores **`33.79%` on Tables vs `PyMuPDF4LLM`'s `56.93%`**.

---

## How `bloodread` Works

### Architecture Overview

Every format flows through zero-copy streaming scanners into one flat `Document -> Page -> Block` AST (`src/ast.blood`). For PDFs, `bloodread` parses objects/XRefs, `/ToUnicode` CMaps, content streams, vector rules, and `/CropBox` clipping, then runs a recursive XY-cut reading-order solver, collinear rule-merging table detector (ruled grids with `colspan`/`rowspan`, booktabs, and borderless aligned rows), and font-aware heading/list/hyphen-dewrap reconstruction.

```mermaid
flowchart TD
    subgraph Formats["Format Parsers (Pure Blood)"]
        PDF["src/pdf/*\nObj/XRef, CMap, Content,\nXY-cut + Table Solver"]
        OOXML["src/formats/office.blood\nDOCX, PPTX, XLSX\n(+ gridSpan / vMerge)"]
        EPUB["src/formats/epub.blood\ncontainer.xml -> OPF spine"]
        HTML["src/formats/html.blood\nStreaming HTML\n(+ colspan / rowspan)"]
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

### Two-Tier Parsing Model (Keeping Core Pure)

`bloodread` keeps Tier 0 **100% deterministic, zero-ML, and sub-megabyte**. Pages containing raster scans, vector-outlined glyphs, or garbled `/ToUnicode` CMaps are flagged automatically (`confidence` + `flags`) so callers can optionally route **only those pages** to an external OCR CLI or OpenAI-compatible VLM via [examples/tier1_escalate.py](examples/tier1_escalate.py). See [docs/HYBRID_ROADMAP.md](docs/HYBRID_ROADMAP.md) for the planned optional `bloodread-hybrid` companion track.

```mermaid
flowchart LR
    In["Input Document\n(PDF / DOCX / XLSX / PPTX\nEPUB / HTML / CSV / TSV)"] --> T0["bloodread Core (Tier 0)\n441-704 KB native or\n120.0 KB gz Wasm (0 deps)"]
    T0 --> AST["Canonical Document AST\n(blocks, bbox, confidence, flags)"]
    AST --> Gate{"Page flagged?\nencrypted | unsupported_filter |\nunmapped_font | garbled_cmap |\nscanned | empty | conf < 70"}
    Gate -- "No (born-digital)" --> Out["Markdown / HTML spans /\nJSON AST / MCP stdio"]
    Gate -- "Yes (optional Tier 1)" --> Esc["Pluggable Escalation\nexamples/tier1_escalate.py\n(CLI OCR or OpenAI VLM)"]
    Esc --> Out
```

### Distribution & Language Bindings

```mermaid
flowchart LR
    Core["bloodread Core\n(Pure Blood 0.0.26)"]
    Core --> CLI["Native CLI\nopt z: 440.8 KB\nopt 3: 703.5 KB"]
    Core --> WASM["bloodread_lib.wasm\n340.1 KB raw / 120.0 KB gz\n0 imports"]
    CLI --> Py["bindings/python/\nZero-dep + LangChain /\nLlamaIndex loaders"]
    CLI --> Rs["bindings/rust/\nZero-dep safe crate"]
    CLI --> Go["bindings/go/\nCGo-free os/exec wrapper"]
    CLI --> T1["examples/tier1_escalate.py\nOptional OCR / VLM hook"]
    WASM --> JS["bindings/node/\nNode 18+ / Bun / Edge /\nBrowser Wasm loader"]
```

---

## Quick Start

### CLI & MCP Server

```bash
# Parse any supported format to clean Markdown (stdout)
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

### Optional Tier-1 Escalation (Flagged Pages Only)

```bash
# Inspect routing decisions without calling any external tool:
python3 examples/tier1_escalate.py report.pdf --dry-run

# Escalate flagged pages to a CLI OCR tool:
python3 examples/tier1_escalate.py report.pdf --cmd "tesseract-page {input} {page}"

# Or to an OpenAI-compatible VLM endpoint (Ollama, vLLM, etc.):
python3 examples/tier1_escalate.py report.pdf \
  --vlm-url http://localhost:11434/v1/chat/completions \
  --vlm-model qwen2.5-vl \
  --render-cmd "pdftoppm -png -f {page} -l {page} -singlefile {input} {out_prefix}"
```

### Language Wrappers (`bindings/`)

| Language | Path | Mechanism | Verified Locally |
|---|---|---|---|
| **Python** *(+ LangChain / LlamaIndex loaders)* | [bindings/python/](bindings/python/) | Zero-dep CLI wrapper (`BLOODREAD_BIN` / `PATH`) | Tested (`python3`) |
| **Node / Bun / TS / Edge / Browser** | [bindings/node/](bindings/node/) | Zero-import `bloodread_lib.wasm` (`blood_alloc` / `blood_free`) | Tested (`node v22.22.2`, `bun 1.3.1`) |
| **Rust** | [bindings/rust/](bindings/rust/) | Zero-dep safe crate wrapping CLI | Compile-checked (`rustc --edition=2021`) |
| **Go** | [bindings/go/](bindings/go/) | Zero-dep, CGo-free `os/exec` wrapper | *Not locally compile-tested (`go` missing)* |

---

## Benchmarks: Lightweight, Zero-ML Document Parsers

Document parsing benchmarks naturally fall into two distinct segments:
- **Lightweight, deterministic, zero-ML engines** *(this project's segment)*: Python, C/C++, Rust, Java, and Blood libraries running locally on CPU without neural weights or cloud APIs.
- **Heavy ML / VLM / commercial OCR & agentic pipelines** *(separate segment)*: multi-GB neural weights or paid APIs handling scans, handwriting, charts, LaTeX synthesis, and schema extraction.

### 1. Generalization Check First: `ParseBench v1` (Open-Source Local Parsers)

Evaluated with `llamaindex/ParseBench`'s official deterministic evaluators (`TEDSMetric` + `numba`, `create_test_rule`). **Not tuned on during layout development** — this is the best indicator of out-of-sample table and formatting accuracy. All 1,010 unique PDFs parsed cold in **`6.58s` (`6.52 ms/PDF`), `0` errors** (`164` / `16.2%` are scanned `<20`-char pages). Full JSON: [bench/parsebench_v1_results.json](bench/parsebench_v1_results.json).

| Engine *(OS – Local)* | Tables (`TEDS`) | Content Faithfulness | Semantic Formatting | Charts | Visual Grounding |
|---|---:|---:|---:|---:|---:|
| **`bloodread v0.4.0`** *(opt-in `--styles`)* | `33.79%` *(non-empty: `38.69%`, struct: `43.06%`)* | `61.63%` *(partial 200/506 alpha; `71.0%` non-empty)*† | **`23.82%`** *(non-empty: `29.17%`; default: `18.30%`)* | N/A *(Tier 1)* | `100%` JSON `bbox` *(unscored)* |
| `PyMuPDF4LLM` | **`56.93%`** | **`75.25%`** | **`56.66%`** | `1.63%` | **`61.09%`** |
| `Warp Ingest` | **`57.50%`** | `72.24%` | `42.94%` | `2.45%` | `21.50%` |
| `LiteParse (no OCR)` | `42.4%` | `70.0%` | `38.5%` | `1.8%` | `31.8%` |
| `OpenDataLoader` | `35.18%` | `66.06%` | `34.07%` | `0.92%` | `10.77%` |
| `pdf-inspector` | `26.64%` | `56.06%` | `35.07%` | `5.29%` | `9.91%` |
| `MarkItDown` | `15.77%` | `64.54%` | `0.91%` | `2.02%` | `9.90%` |
| `PyMuPDF (HTML)` | `0.00%` | `55.63%` | `18.26%` | `0.00%` | `9.20%` |
| `PyMuPDF (Text)` | `0.00%` | `68.28%` | `0.95%` | `0.00%` | `10.86%` |
| `pypdf` | `0.00%` | `62.50%` | `0.91%` | `0.00%` | `10.92%` |

*Notes: On `ParseBench v1`, `bloodread` trails `PyMuPDF4LLM` (`56.93%`) and `Warp Ingest` (`57.50%`) on **Tables** (`33.79%`) — mostly borderless tables and scanned pages. `v0.4.0` improved `is_italic` (`0.31% → 21.47%`) and `is_bold` (`17.21% → 26.08%`) under `--styles`; subsetted fonts without `/BaseFont` weight/slant names remain the primary gap. `†` Content Faithfulness (`141,322` rules) stopped early on Python `re.findall` backtracking; two independent slices converged at `~71.0%` non-empty.*

---

### 2. Real-World PDF Speed & Reliability (**1,220 PDFs**)

Measured using alternating execution order per document (best-of-3 on the 200-PDF and 400-page suites; best-of-1 on the 1,011 enterprise PDFs) reporting `mean`, `p50`, `p95`, `p99`, `max`, and `Pass%`. **`Pass%` strictly means exit code `0` with no crash or hang — it does not guarantee non-empty text** *(e.g. encrypted PDFs exit `0` with `0` blocks and emit a loud `stderr` warning + `encrypted` flag)*. `bloodread` runs **cold CLI per document** (including OS process startup, file I/O, layout analysis, table solving, HTML spans, and Markdown rendering); every other library runs **warmed in-process** with zero startup cost. Full JSON: [bench/pdf_oxide_style_results.json](bench/pdf_oxide_style_results.json).

![Real-World PDF Latency across 1,220 PDFs](docs/assets/oxide_style_speed.png)

#### `opendataloader-bench` (200 real-world PDFs, best-of-3)

| Engine | Core / Mode | Pass% | Total | Mean ms | p50 ms | p95 ms | p99 ms | Max ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`bloodread v0.3.0`** | **Blood (cold CLI, Markdown)** | **`100.0%`** | **`0.473s`** | **`2.36`** | **`2.01`** | **`2.96`** | **`3.63`** | **`55.12`** |
| `pypdfium2` | C++ / PDFium (warm text) | `100.0%` | `0.884s` | `4.42` | `3.78` | `6.78` | `11.30` | `88.71` |
| `pymupdf` | C / MuPDF (warm text) | `100.0%` | `1.149s` | `5.75` | `5.04` | `9.60` | `12.01` | `103.38` |
| `pdf_oxide` | Rust (warm text) | `100.0%` | `1.378s` | `6.89` | `6.11` | `12.90` | `21.58` | `64.94` |
| `pdf_oxide` | Rust (warm Markdown) | `100.0%` | `1.844s` | `9.22` | `7.76` | `16.28` | `25.33` | `140.23` |
| `pypdf` | Python (warm text) | `100.0%` | `7.318s` | `36.59` | `22.67` | `54.31` | `82.59` | `2,075.28` |

#### 9-PDF PyMuPDF-similarity Holdout (**400 pages**, best-of-3)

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

Across all **1,220 real-world PDFs**: `bloodread` finishes in **`4.075s`** (`100.0%` pass) vs `10.654s` for warm plain `pymupdf` (`2.61×` faster total; `1,140/1,220` paired wins) and `23.954s` for warm `pdf_oxide` Markdown (`5.88×` faster total; `1,101/1,220` paired wins). *(On tiny ~4.4 KB synthetic conformance fixtures, subprocess spawn adds ~1–2 ms overhead.)*

---

### 3. Footprint & Peak Memory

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

### 4. Multi-Format Coverage & Speed — **114 Files Across All 8 Supported Formats**

Corpus: `Unstructured-IO/unstructured/example-docs` (`PDF`, `DOCX`, `XLSX`, `PPTX`, `EPUB`, `HTML`, `CSV`, `TSV`). Compared fairly against warm in-process `markitdown[all]`. `bloodread OK` / `markitdown OK` count exit-`0` runs (see footnotes for encrypted files that return `0` blocks with a `stderr` warning in `v0.4.1`). Full JSON: [bench/multiformat_results_all.json](bench/multiformat_results_all.json).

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

*Notes: `§` Both refused encrypted `password_protected.xlsx`. `†` Encrypted `pdf/password.pdf` and `pdf/copy-protected.pdf` exit `0` with `0` blocks — as of **`v0.4.1`**, both emit loud `stderr` warnings and `flags: ["encrypted"]` (`confidence: 0`). `markitdown[all]` failed 4 PDFs (`DA-619p.pdf`, `invalid-pdf-structure-pdfminer-entire-doc.pdf`, `password.pdf`, `pdf-bad-color-space.pdf`). `‡` `markitdown` over-segments PDF layouts into extra `| --- |` lines. The comparison run shared CPU with `ParseBench` Content Faithfulness (idle `bloodread v0.4.1` parsed all 114 files in **`1.49s`**), so `11.9×` is a conservative lower bound.*

---

### 5. 9-PDF PyMuPDF-similarity Holdout (**400 Pages**)

> *Note: This suite measures **normalized text similarity to PyMuPDF** — not ground-truth reading-order or table correctness. Because per-document deltas are reported below, treat it as a regression check rather than a strictly blind holdout.*

9 PDFs (`BERT`, `DeepSeek-R1 2025`, `FlashAttention`, `GPT-2`, `ResNet`, `IRS 1040`, `IRS W-4`, `NIST CSF 2.0`, `RFC 9110`). `0` replacement chars (``) across all 400 pages. `v0.4.1` finished in **`788.9 ms` (`1.97 ms/page`)** with `mean_sim_pymupdf_raw = 0.872` and `mean_sim_pymupdf_html_stripped = 0.789`. Full JSON: [bench/holdout_results.json](bench/holdout_results.json).

![9-PDF PyMuPDF-similarity Holdout on 400 pages](docs/assets/holdout_generalization.png)

---

## Cross-Segment Global Context: `opendataloader-bench` (200 PDFs, All 16 Engines)

> *Evaluated with the exact official `evaluator.py` (`NID` on 200 docs, `TEDS` on 42 docs, `MHS` on 107 docs) from `opendataloader-project/opendataloader-bench` (Apache-2.0). **Disclosure:** `bloodread`'s layout heuristics were iteratively tuned against this 200-PDF suite (`0.7103 → 0.8609`). Treat **`ParseBench v1` above** as the primary generalization measure. Raw per-document proof: [bench/evidence/odl_v041_evaluation.json](bench/evidence/odl_v041_evaluation.json) & [odl_v041_evaluation.csv](bench/evidence/odl_v041_evaluation.csv) (identical score to `v0.4.0`: [odl_v040_evaluation.json](bench/evidence/odl_v040_evaluation.json)). Summary: [bench/opendataloader_bench_results.json](bench/opendataloader_bench_results.json). Runner: [bench/run_odl_bench.py](bench/run_odl_bench.py).*

![opendataloader-bench 200 PDFs Overall Accuracy](docs/assets/leaderboard_overall.png)

![Pareto Frontier: Speed vs Accuracy on 200 PDFs](docs/assets/speed_vs_score.png)

| # | Engine | Segment | Overall | NID (200) | TEDS (42) | MHS (107) | Total 200-PDF s | s/page |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `opendataloader-hybrid` | ML / Hybrid | `0.9066` | `0.9337` | `0.9276` | `0.8208` | `92.55s` | `0.4627` |
| 2 | `nutrient` *(Commercial)* | Commercial SDK | `0.8851` | `0.9250` | `0.7081` | `0.8190` | `1.67s` | `0.0083` |
| 3 | `docling` | ML (Multi-GB) | `0.8817` | `0.8984` | `0.8871` | `0.8240` | `152.44s` | `0.7622` |
| 4 | `opendataloader-hybrid-hydrogen` | ML / Hybrid | `0.8768` | `0.9260` | `0.7958` | `0.7685` | `1,013.58s` | `5.0679` |
| **5** | **`bloodread v0.4.1` (cold)** | **Lightweight (`703.5 KB`, 0 deps)** | **`0.8609`** *(tuned)* | **`0.9090`** | **`0.7429`** | **`0.7705`** | **`0.789s`** | **`0.0039`** |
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

- **`#5 / 16` overall (`0.860897`, tuned) — comparable to / effectively tied with `#6` `marker` (`0.860836`, `+0.00006` gap) at a tiny fraction of the size and runtime; `#4 / 16` on `NID` (`0.9090`), `#1 / 16` on speed (`0.789s` cold CLI; `v0.3.0` `0.666s`), and `#1` among lightweight zero-ML engines on this benchmark.**
- Full leaderboard snapshots for adjacent suites (`ParseBench v1` 158 rows, `ParseBench v2` 69 rows, `ExtractBench` 76 rows, `RD-TableBench` published scores) are stored in [bench/extra_leaderboards.json](bench/extra_leaderboards.json), with scope notes in [bench/extra_benchmarks.json](bench/extra_benchmarks.json): `upstage/dp-bench` uses the exact same 200 PDFs as `opendataloader-bench` (not double-counted); `RD-TableBench` wraps Roboflow PNG scans (`_png.rf.*.pdf`); `ExtractBench` requires an LLM/agent; `OmniDocBench` / `MDPBench` are page-image OCR suites; `DocLayNet` evaluates bounding-box object detection (`mAP`).

---

## Building & Reproducing Benchmarks

Requires [Blood 0.0.26](https://github.com/anomalyco/blood).

```bash
blood check && blood test

# Native stripped binaries
blood build --opt z --lto full -o dist/bloodread-optz && strip dist/bloodread-optz
blood build --opt 3 --lto full -o dist/bloodread-opt3 && strip dist/bloodread-opt3

# Freestanding zero-import WebAssembly module
blood build --emit cdylib --target wasm32-unknown --opt z -o dist/bloodread_lib.wasm

# Reproduce benchmark suites & charts
# 1. Official 200-PDF opendataloader-bench (invokes unmodified src/evaluator.py)
git clone --depth 1 https://github.com/opendataloader-project/opendataloader-bench /tmp/odl-bench
python bench/run_odl_bench.py --bloodread dist/bloodread-opt3 --odl-dir /tmp/odl-bench --out-dir /tmp/odl_runs --engine bloodread-v041

# 2. ParseBench v1 deterministic evaluators (Tables + Formatting; pass --styles for inline bold/italic)
python bench/run_parsebench_v1.py --bloodread dist/bloodread-opt3 --pb-repo /path/to/ParseBench --pb-data /path/to/llamaindex-ParseBench --dimensions tables,formatting --styles --out-json bench/parsebench_v1_results.json

# 3. 9-PDF PyMuPDF-similarity holdout, 1,220-PDF speed, 114-file multi-format & charts
python bench/run_holdout_bench.py --bloodread dist/bloodread-opt3 --pdf-dir /path/to/holdout_pdfs --out-json bench/holdout_v041.json
python bench/pdf_oxide_style_bench.py
python bench/run_multiformat_bench.py dist/bloodread-opt3 /path/to/unstructured/example-docs bench/multiformat_results_all.json
python bench/run_bench.py --bloodread dist/bloodread-opt3 --out-json bench/results_v030.json
python bench/generate_charts.py
```

---

## Version History & Roadmap

| Version | Highlights | Key Verified Metrics |
|---|---|---|
| `v0.1.0` | Indirect `/Contents`, collinear H/V rule merge, borderless solver, indirect `/Widths`, H-then-V XY-cut | 200-PDF `opendataloader-bench`: `0.7103 → 0.8165` (`#11/16`) |
| `v0.2.0` | `/CropBox` clipping, `gap_factor=0.58`, caption split, chart reject, bold headings, un-ruled headers | `0.8165 → 0.8618` (`NID 0.9098`, `TEDS 0.7382`) |
| `v0.2.1` | Language-agnostic drop-cap rule, lone-bullet merge, `[RFCxxxx]` guard, 2-tier `TJ` split | 400p holdout `sim_pymupdf 0.880 → 0.882`, `0.8605` |
| `v0.2.2` | `any_out` fast-check before `/CropBox` clone, short-label space restoration | LLaMA allocs `-8.7%`, `0.8606` |
| `v0.3.0` | Universal `colspan`/`rowspan` HTML tables, Tier-1 wrapper, bindings, CI/CD, 1,220-PDF & 114-file suites | `0.860897` (`#5/16`), `0.666s` cold CLI, `113/114` multi-format |
| `v0.4.0` | 100% per-block JSON `bbox` (`2,916/2,916`), italic detection + opt-in `--styles`, version sync | `0.860897` (`#5/16`), peak RSS `8.77 / 8.90 MB`, 400p `841.8 ms`, Formatting `18.30% → 23.82%` |
| **`v0.4.1`** | **External audit hardening: `ASCII85Decode` + `LZWDecode` + chained `/Filter` arrays (ReportLab), loud `stderr` warnings & flags for encrypted PDFs / unsupported filters / unmapped Type0 CJK fonts, sparse XLSX `XFD` DoS fix + caps, honest README** | **`31/31` tests, `0.860897` exact parity (`0.789s`), `440.8 / 703.5 KB` native, `120.0 KB` gz Wasm, `XFD` 500-row XLSX `7.8 KB` out / `2.47 MB` RSS** |
| *Planned* | **Empty-password RC4/AES PDF decryption** + **`bloodread-hybrid` (Segment 1 companion)** | See [docs/HYBRID_ROADMAP.md](docs/HYBRID_ROADMAP.md) |

---

## License

[MIT](LICENSE) © 2026 Thanniru Sai Teja. Use, modify, and build commercial products freely with attribution.
