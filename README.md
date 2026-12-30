# bloodread

A minimal, zero-dependency, universal **document → Markdown & JSON AST** engine written in **Blood**.

- **Zero external runtime deps:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Tiny footprint (`v0.4.0`):** **`429.0 KB`** (`--opt z`) / **`684.5 KB`** (`--opt 3 --lto full`) stripped native binary, and **`331.1 KB` raw / `116.5 KB` gzip-9** freestanding **WebAssembly (`.wasm`)** with **zero imports**.
- **Production RAG features (`v0.4.0`):** **`100%` per-block JSON `bbox: [x0, y0, x1, y1]`** (`2,916/2,916` blocks on 200 ODL PDFs) for click-to-source visual grounding, **opt-in `--styles`** for inline `**bold**` / `*italic*` Markdown, and universal `colspan`/`rowspan` HTML tables — with **zero regression** on default Markdown!
- **Two clear segments in document parsing:**
  - **Segment 2 — Lightweight, Deterministic, Zero-ML Parsers *(our category)*:** `bloodread`, `pdf_oxide`, `PyMuPDF` / `PyMuPDF4LLM`, `pypdfium2`, `pypdf`, `pdfplumber`, `MarkItDown`, `OpenDataLoader` (local), `EdgeParse`, `Unstructured` (fast), `LiteParse` (no OCR). **`bloodread v0.3.0` leads this segment on footprint, real-world speed (`1,220` PDFs, `5.88×` faster total than warm `pdf_oxide`, `1,101/1,220` wins), multi-format zero-dep coverage (`113/114`), and born-digital 200-PDF accuracy (`0.860897`, `#1` lightweight).**
  - **Segment 1 — Heavy ML / VLM / Commercial OCR & Agentic Pipelines *(separate category)*:** `Docling`, `Marker`, `MinerU`, `LlamaParse`, `Reducto`, `Surya OCR 2`, `PaddleOCR-VL`, `ExtractBench` agents. Multi-GB weights or paid APIs that handle **scans, handwriting, charts, formulas → LaTeX, and schema extraction** alongside parsing. Reported separately below for honest cross-segment context (`#5 / 16` overall on 200-PDF `opendataloader-bench`!).
- **Multi-format out of the box:** parses **`PDF`**, **`DOCX`**, **`XLSX`**, **`PPTX`**, **`EPUB`**, **`HTML`**, **`CSV`**, and **`TSV`** into one canonical AST (`src/ast.blood`).

---

## Segment 2: Lightweight Zero-ML Benchmark Leaderboards *(Our Category)*

### 1. Real-World Speed Showdown — **1,220 PDFs (`pdf_oxide` Alternating-Order Methodology)**

> *Reproduces `yfedoseev/pdf_oxide`'s own `benchmarks/speed_claims.json` methodology: alternating execution order per document, best-of-3 on `opendataloader-bench` (200 PDFs) & blind holdout (9 PDFs, 400 pages), best-of-1 on `ParseBench v1` (1,011 enterprise PDFs). **Handicap intentionally left against `bloodread`:** `bloodread v0.3.0` (`664.5 KB`, frozen) ran **cold CLI per document** (OS process spawn + open + XY-cut layout + table solver + `colspan`/`rowspan` HTML + Markdown render), while **every competitor ran warmed in-process** with zero startup cost. Full JSON: [bench/pdf_oxide_style_results.json](bench/pdf_oxide_style_results.json) | Script: [bench/pdf_oxide_style_bench.py](bench/pdf_oxide_style_bench.py).*

![Segment 2 Speed Showdown across 1,220 Real-World PDFs](docs/assets/oxide_style_speed.png)

#### A. `opendataloader-bench` (200 real-world PDFs, best-of-3, alternating order)

| Engine | Pass% | Total | Mean ms | p50 ms | p95 ms | p99 ms | Max ms | `bloodread` wins | Speedup *(med / tot)* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`bloodread v0.3.0` (cold CLI, MD)** | **`100.0%`** | **`0.473s`** | **`2.36`** | **`2.01`** | **`2.96`** | **`3.63`** | **`55.12`** | — | — |
| `pdf_oxide` (warm, `to_markdown`) | `100.0%` | `1.844s` | `9.22` | `7.76` | `16.28` | `25.33` | `140.23` | **`199 / 200` (`99.5%`)** | **`3.84×` / `3.90×`** |
| `pdf_oxide` (warm, plain `extract_text`) | `100.0%` | `1.378s` | `6.89` | `6.11` | `12.90` | `21.58` | `64.94` | **`198 / 200` (`99.0%`)** | **`2.96×` / `2.92×`** |
| `pymupdf` (warm, plain `get_text`) | `100.0%` | `1.149s` | `5.75` | `5.04` | `9.60` | `12.01` | `103.38` | **`197 / 200` (`98.5%`)** | **`2.32×` / `2.43×`** |
| `pypdfium2` (warm, plain `get_text`) | `100.0%` | `0.884s` | `4.42` | `3.78` | `6.78` | `11.30` | `88.71` | **`193 / 200` (`96.5%`)** | **`1.85×` / `1.87×`** |
| `pypdf` (warm, plain `extract_text`) | `100.0%` | `7.318s` | `36.59` | `22.67` | `54.31` | `82.59` | `2,075.28` | **`200 / 200` (`100.0%`)** | **`11.45×` / `15.49×`** |

#### B. Blind Holdout (9 long PDFs, **400 pages**, best-of-3, alternating order)

| Engine | Pass% | Total | Mean ms | p50 ms | p95 ms | p99 ms | Max ms | `bloodread` wins | Speedup *(med / tot)* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`bloodread v0.3.0` (cold CLI, MD)** | **`100.0%`** | **`0.318s`** | **`35.29`** | **`16.23`** | **`109.77`** | **`130.05`** | **`135.12`** | — | — |
| `pdf_oxide` (warm, `to_markdown`) | `100.0%` | `4.866s` | `540.65` | `298.17` | `1,456.56` | `1,731.20` | `1,799.86` | **`9 / 9` (`100.0%`)** | **`19.68×` / `15.32×`** |
| `pdf_oxide` (warm, plain `extract_text`) | `100.0%` | `3.617s` | `401.93` | `259.62` | `1,113.85` | `1,306.93` | `1,355.20` | **`9 / 9` (`100.0%`)** | **`10.48×` / `11.39×`** |
| `pymupdf` (warm, plain `get_text`) | `100.0%` | `1.385s` | `153.85` | `77.18` | `404.76` | `462.37` | `476.77` | **`9 / 9` (`100.0%`)** | **`4.94×` / `4.36×`** |
| `pypdfium2` (warm, plain `get_text`) | `100.0%` | `1.162s` | `129.16` | `65.80` | `398.03` | `475.03` | `494.28` | **`9 / 9` (`100.0%`)** | **`3.56×` / `3.66×`** |
| `pypdf` (warm, plain `extract_text`) | `100.0%` | `16.956s` | `1,883.97` | `852.03` | `6,698.11` | `8,841.04` | `9,376.78` | **`9 / 9` (`100.0%`)** | **`42.90×` / `53.38×`** |

#### C. `ParseBench v1` (1,011 enterprise PDFs, best-of-1, alternating order)

| Engine | Pass% | Total | Mean ms | p50 ms | p95 ms | p99 ms | Max ms | `bloodread` wins | Speedup *(med / tot)* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`bloodread v0.3.0` (cold CLI, MD)** | **`100.0%`** | **`3.284s`** | **`3.25`** | **`2.91`** | **`5.59`** | **`9.64`** | **`30.62`** | — | — |
| `pdf_oxide` (warm, `to_markdown`) | `100.0%` | `17.244s` | `17.06` | `12.29` | `42.90` | `100.56` | `490.01` | **`893 / 1,011` (`88.3%`)** | **`4.15×` / `5.25×`** |
| `pdf_oxide` (warm, plain `extract_text`) | `100.0%` | `12.811s` | `12.67` | `9.23` | `33.20` | `71.11` | `273.19` | **`874 / 1,011` (`86.4%`)** | **`3.11×` / `3.90×`** |
| `pymupdf` (warm, plain `get_text`) | `100.0%` | `8.120s` | `8.03` | `6.68` | `16.98` | `30.84` | `127.02` | **`934 / 1,011` (`92.4%`)** | **`2.31×` / `2.47×`** |

- **Combined 1,220 real-world PDFs:** **`bloodread v0.3.0` `4.075s`** (`100.0%` pass) vs **`pdf_oxide` warm `to_markdown` `23.954s`** (**`5.88×` faster total, `1,101 / 1,220` = `90.2%` wins**) and **`pymupdf` warm plain `get_text` `10.654s`** (**`2.61×` faster total, `1,140 / 1,220` = `93.4%` wins**).
- *Honest note on `pdf_oxide`'s `0.8 ms` headline:* `pdf_oxide`'s `0.8 ms` mean is measured on `veraPDF`/`pdf.js`/`SafeDocs` conformance fixtures (`4.4 KB` median file size), where a cold CLI subprocess spawn adds ~1–2 ms fixed overhead. The numbers above measure **real-world PDFs** (`100 KB–4+ MB`).

---

### 2. Footprint & Peak Memory

![Footprint and Peak Memory Comparison](docs/assets/footprint_ram.png)

| Artifact | Size on Disk / Install | Peak RSS |
|---|---|---|
| **`bloodread_lib.wasm`** (freestanding, 0 imports) | **`116.5 KB` gzip-9** (`331.1 KB` raw) | — |
| **`bloodread --opt z`** (native stripped, all 8 formats + MCP) | **`429.0 KB`** (`439,280 B`) | **`8.77 MB`** *(peak / 200 PDFs)* |
| **`bloodread --opt 3 --lto full`** (native stripped, fastest) | **`684.5 KB`** (`700,880 B`) | **`8.90 MB`** *(peak / 200 PDFs)* |
| `edgeparse` *(reported)* | `~15 MB` single binary | Very low |
| `pdf_oxide` *(measured wheel)* | `63.2 MB` | `42.47 MB` *(4.3 MB PDF)* |
| `pymupdf4llm` *(measured)* | `118.0 MB` + `numpy`/`onnxruntime` | `265.02 MB` *(4.3 MB PDF)* |
| `markitdown[all]` isolated venv *(measured `site-packages`)* | `1.1 GB` *(with ParseBench deps)* | `115.72 MB` *(4.3 MB PDF, `[pdf]`)* |
| Heavy ML parsers (`docling` / `marker`, reported) | `~2–6 GB+` | `8–16 GB+` |

---

### 3. Multi-Format Benchmark — **114 Files, All 8 Formats (`bloodread` vs Fair `markitdown[all]`)**

> *Corpus: `Unstructured-IO/unstructured/example-docs` (all 8 formats `bloodread` supports). Frozen `v0.3.0` binary, zero tuning. Full JSON: [bench/multiformat_results_all.json](bench/multiformat_results_all.json) (prior `[pdf]` run kept in [bench/multiformat_results.json](bench/multiformat_results.json)). Script: [bench/run_multiformat_bench.py](bench/run_multiformat_bench.py).*

![Multi-Format Benchmark: 114 files across 8 formats, fair markitdown[all]](docs/assets/multiformat_bench.png)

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

- Exact table-count parity across `CSV` (`10/10`), `DOCX` (`15/15`), `EPUB` (`22/22`), `PPTX` (`11/11`), and `XLSX` (`13/13`).
- *`§` Both honestly refused encrypted `password_protected.xlsx`. `†` Encrypted `pdf/password.pdf` exited `0` with `0 bytes` on `bloodread`; `markitdown[all]` failed 4 PDFs (`DA-619p.pdf`, `invalid-pdf-structure-pdfminer-entire-doc.pdf`, `password.pdf`, `pdf-bad-color-space.pdf`). `‡` `markitdown` over-segments PDF layouts into extra `| --- |` lines. Note: this run shared CPU with `ParseBench` Content Faithfulness (idle `bloodread` parsed the 114 files in `2.21s`), so `11.9×` is a conservative lower bound.*

---

### 4. Blind Generalization Holdout (9 Completely Unseen PDFs, 400 Pages)

> *Full JSON: [bench/holdout_results.json](bench/holdout_results.json). None of these 9 PDFs (`BERT`, `DeepSeek-R1 2025`, `FlashAttention`, `GPT-2`, `ResNet`, `IRS 1040`, `IRS W-4`, `NIST CSF 2.0`, `RFC 9110`) were inspected during tuning. `0` replacement chars (``) across all 400 pages.*

![Blind Generalization Holdout on 400 unseen pages](docs/assets/holdout_generalization.png)

- With HTML `<table>` tags stripped (apples-to-apples vs plain-text `pymupdf`), **every single holdout PDF tied or improved `v0.2.2 → v0.3.0`**: `BERT +0.004`, `ResNet +0.019`, `IRS 1040 +0.008`, `IRS W-4 +0.006`, `RFC 9110 +0.001`, all others `+0.000`.

---

### 5. `ParseBench v1` — Lightweight Tier Comparison *(Honest Gaps Included)*

> *Frozen `bloodread v0.3.0` ran all 1,010 unique `llamaindex/ParseBench` v1 PDFs cold in **`6.58s` (`6.52 ms/PDF`), `0` errors** (`164` / `16.2%` produced `<20` chars — scans/OCR PDFs). Full JSON: [bench/parsebench_v1_results.json](bench/parsebench_v1_results.json). Official leaderboard snapshot: [bench/extra_leaderboards.json](bench/extra_leaderboards.json).*

| Lightweight Engine *(OS – Local)* | Tables (`TEDS`) | Content Faithfulness | Semantic Formatting | Charts | Visual Grounding |
|---|---:|---:|---:|---:|---:|
| **`bloodread v0.4.0` *(opt-in `--styles` + JSON `bbox`)*** | **`33.79%`** *(non-empty: `38.69%`, struct: `43.06%`)* | **`61.63%`** *(partial 200/506 alpha; `71.0%` non-empty)*† | **`23.82%`** *(non-empty: `29.17%`; default: `18.30%`)* | N/A *(Tier 1)* | `bbox` emitted *(unscored)* |
| `PyMuPDF4LLM` | `56.93%` | `75.25%` | `56.66%` | `1.63%` | `61.09%` |
| `Warp Ingest` | `57.50%` | `72.24%` | `42.94%` | `2.45%` | `21.50%` |
| `LiteParse (no OCR)` | `42.4%` | `70.0%` | `38.5%` | `1.8%` | `31.8%` |
| `OpenDataLoader` | `35.18%` | `66.06%` | `34.07%` | `0.92%` | `10.77%` |
| `pdf-inspector` | `26.64%` | `56.06%` | `35.07%` | `5.29%` | `9.91%` |
| `MarkItDown` | `15.77%` | `64.54%` | `0.91%` | `2.02%` | `9.90%` |
| `PyMuPDF (HTML)` | `0.00%` | `55.63%` | `18.26%` | `0.00%` | `9.20%` |
| `PyMuPDF (Text)` | `0.00%` | `68.28%` | `0.95%` | `0.00%` | `10.86%` |
| `pypdf` | `0.00%` | `62.50%` | `0.91%` | `0.00%` | `10.92%` |

- **Where `bloodread` leads peers here:** beats `MarkItDown` (`+18.0` pts), `pdf-inspector` (`+7.2` pts), `PyMuPDF (Text/HTML)`, and `pypdf` on Tables, and edges past `PyMuPDF (HTML)` / 20× `MarkItDown` on Formatting — at `6.52 ms/PDF` cold CLI.
- **Honest gaps where `PyMuPDF4LLM` / `Warp Ingest` / `LiteParse` lead on `ParseBench v1`:** `bloodread` does not yet emit inline `**bold**`/`*italic*`/`<u>`/`<sup>`/`$latex$` styling (`is_title 32.05%`, `is_bold 17.21%` heading-only, `is_italic 0.31%`, `is_underline`/`is_sup`/`is_latex 0.00%`) or per-block JSON `bbox` coordinates.
- *`†` Content Faithfulness (`141,322` rules) stopped early due to Python `re.findall` backtracking; two independent slices converged at **`71.0%`** non-empty (`200/506` alphabetical = `61.63%` all / `71.00%` non-empty; `300/506` smallest-first = `54.90%` all / `71.04%` non-empty).*

---

## Architecture

### 1. Two-Tier Hybrid Parsing & Pluggable Escalation

Core `bloodread` stays **100% deterministic, zero-dependency, and sub-megabyte** (Tier 0). Pages with raster scans, vector-outlined text, or garbled `/ToUnicode` CMaps receive low `confidence` scores and structured `flags` (`scanned`, `empty`, `garbled_cmap`, `complex_table`) so callers can optionally escalate **only those pages** to Segment 1 OCR/VLM tools via [examples/tier1_escalate.py](examples/tier1_escalate.py).

```mermaid
flowchart LR
    In["Input Document\n(PDF / DOCX / XLSX / PPTX\nEPUB / HTML / CSV / TSV)"] --> T0["bloodread Tier-0 Core\n(0 deps, 422-664 KB native\nor 114 KB gz Wasm)"]
    T0 --> AST["Canonical Document AST\n(Pages, Blocks, Tables,\nconfidence & flags)"]
    AST --> Check{"Page flagged?\nscanned | empty |\ngarbled_cmap | conf < 70"}
    Check -- "No (born-digital)" --> Out["Markdown / HTML spans /\nJSON AST / MCP stdio"]
    Check -- "Yes (optional Tier 1)" --> Esc["Pluggable Escalation\nexamples/tier1_escalate.py\n(CLI OCR or OpenAI VLM)"]
    Esc --> Out
```

### 2. Multi-Format Canonical AST Pipeline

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

    PDF --> AST["src/ast.blood\nCanonical Document AST"]
    XML --> AST
    CSV --> AST

    AST --> MD["src/render.blood\nMarkdown + HTML span tables"]
    AST --> JSON["src/render.blood\nCanonical JSON AST"]
    AST --> MCP["src/mcp.blood\nJSON-RPC 2.0 MCP Server"]
```

### 3. Distribution & Bindings Ecosystem

```mermaid
flowchart LR
    Core["bloodread Core\n(Pure Blood 0.0.26)"]
    Core --> CLI["Native CLI\nopt z: 422.3 KB\nopt 3: 664.5 KB"]
    Core --> WASM["bloodread_lib.wasm\n324.1 KB raw / 113.9 KB gz\n0 imports"]
    CLI --> Py["bindings/python/\nZero-dep + LangChain /\nLlamaIndex loaders"]
    CLI --> Rs["bindings/rust/\nZero-dep safe crate"]
    CLI --> Go["bindings/go/\nCGo-free os/exec wrapper"]
    CLI --> T1["examples/tier1_escalate.py\nOptional OCR / VLM hook"]
    WASM --> JS["bindings/node/\nNode 18+ / Bun / Edge /\nBrowser Wasm loader"]
```

---

## Usage, Bindings & Reproducibility

### CLI, MCP & Pluggable Tier-1 Escalation

```bash
bloodread report.pdf          # Clean Markdown to stdout (also .docx .xlsx .pptx .epub .html .csv .tsv)
bloodread --styles report.pdf # Opt-in inline **bold** and *italic* Markdown
bloodread --json report.pdf   # Canonical JSON AST (100% bbox [x0,y0,x1,y1], confidence, flags, HTML spans)
bloodread --mcp               # Stdio JSON-RPC 2.0 MCP server

# Escalate ONLY flagged pages to any OCR CLI or OpenAI-compatible VLM:
python3 examples/tier1_escalate.py report.pdf --dry-run
python3 examples/tier1_escalate.py report.pdf --cmd "tesseract-page {input} {page}"
```

### Language Wrappers (`bindings/`)

| Language | Path | Mechanism | Verified Locally |
|---|---|---|---|
| **Python** *(+ LangChain / LlamaIndex)* | [bindings/python/](bindings/python/) | Zero-dep CLI wrapper | Tested (`python3`) |
| **Node / Bun / TS / Edge / Browser** | [bindings/node/](bindings/node/) | Zero-import `bloodread_lib.wasm` | Tested (`node v22.22.2`, `bun 1.3.1`) |
| **Rust** | [bindings/rust/](bindings/rust/) | Zero-dep safe crate wrapping CLI | Compile-checked (`rustc --edition=2021`) |
| **Go** | [bindings/go/](bindings/go/) | Zero-dep, CGo-free `os/exec` wrapper | *Not locally compile-tested (`go` missing)* |

### Building from Source & Reproducing Every Benchmark

Requires [Blood 0.0.26](https://github.com/anomalyco/blood).

```bash
# 1. Check, test, and build native + freestanding Wasm
blood check && blood test
blood build --opt z --lto full -o dist/bloodread-optz && strip dist/bloodread-optz
blood build --opt 3 --lto full -o dist/bloodread-opt3 && strip dist/bloodread-opt3
blood build --emit cdylib --target wasm32-unknown --opt z -o dist/bloodread_lib.wasm

# 2. Reproduce Segment 2 benchmarks (requires python venv with pymupdf, pypdf,
#    pypdfium2, pdf_oxide, markitdown[all], matplotlib)
python bench/pdf_oxide_style_bench.py
python bench/run_multiformat_bench.py dist/bloodread-opt3 /path/to/unstructured/example-docs bench/multiformat_results_all.json
python bench/run_bench.py --bloodread dist/bloodread-opt3 --out-json bench/results_v030.json
python bench/generate_charts.py
```

---

## Segment 1 Cross-Segment Context: Heavy ML / VLM / Commercial Pipelines *(200-PDF Global Leaderboard)*

> *Separate category from Segment 2: Segment 1 systems run multi-GB neural weights or paid cloud APIs to handle raster scans, handwriting, charts, formulas → LaTeX, and schema extraction alongside parsing. We still test `bloodread v0.3.0` on the **exact same official 200-PDF `opendataloader-bench` evaluator** (`evaluator.py`) to show where a `664.5 KB` zero-ML engine lands globally.*

![opendataloader-bench 200 PDFs Overall Accuracy](docs/assets/leaderboard_overall.png)

![Pareto Frontier: Speed vs Accuracy on 200 PDFs](docs/assets/speed_vs_score.png)

| # | Engine | Segment | Overall | NID (200) | TEDS (42) | MHS (107) | Total 200-PDF s | s/page |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `opendataloader-hybrid` | Segment 1 (JVM + ML) | `0.9066` | `0.9337` | `0.9276` | `0.8208` | `92.55s` | `0.4627` |
| 2 | `nutrient` *(Commercial)* | Segment 1 (Commercial SDK) | `0.8851` | `0.9250` | `0.7081` | `0.8190` | `1.67s` | `0.0083` |
| 3 | `docling` | Segment 1 (Multi-GB ML) | `0.8817` | `0.8984` | `0.8871` | `0.8240` | `152.44s` | `0.7622` |
| 4 | `opendataloader-hybrid-hydrogen` | Segment 1 (JVM + ML) | `0.8768` | `0.9260` | `0.7958` | `0.7685` | `1,013.58s` | `5.0679` |
| **5** | **`bloodread-opt3` (`v0.3.0`, cold)** | **Segment 2 (`664.5 KB`, 0 deps)** | **`0.8609`** | **`0.9090`** | **`0.7429`** | **`0.7705`** | **`0.666s`** | **`0.0033`** |
| 6 | `marker` | Segment 1 (Multi-GB ML) | `0.8608` | `0.8897` | `0.8076` | `0.7956` | `10,786.44s` | `53.9322` |
| 7 | `opendataloader-hybrid-helium` | Segment 1 (JVM + ML) | `0.8451` | `0.8789` | `0.8068` | `0.7549` | `1,724.00s` | `8.6200` |
| 8 | `unstructured-hires` | Segment 1 (ML model) | `0.8414` | `0.9038` | `0.5883` | `0.7486` | `601.62s` | `3.0081` |
| 9 | `edgeparse` | Segment 2 (`~15 MB`) | `0.8370` | `0.8938` | `0.7174` | `0.7061` | `7.26s` | `0.0363` |
| 10 | `opendataloader` *(local)* | Segment 2 (Java 11+) | `0.8312` | `0.9023` | `0.4887` | `0.7395` | `3.00s` | `0.0150` |
| 11 | `mineru` | Segment 1 (Multi-GB ML) | `0.8311` | `0.8574` | `0.8730` | `0.7430` | `1,192.30s` | `5.9615` |
| 12 | `pdf_oxide` *(warm py)* | Segment 2 (`63.2 MB` wheel) | `0.7726` | `0.9168` | `0.5337` | `0.4608` | `2.31s` | `0.0116` |
| 13 | `pymupdf4llm` | Segment 2 (`118 MB`) | `0.7316` | `0.8851` | `0.4010` | `0.4122` | `18.17s` | `0.0909` |
| 14 | `unstructured` | Segment 2 | `0.6858` | `0.8818` | `0.0000` | `0.3877` | `15.46s` | `0.0773` |
| 15 | `markitdown` | Segment 2 | `0.5885` | `0.8437` | `0.2729` | `0.0000` | `22.79s` | `0.1140` |
| 16 | `liteparse` | Segment 2 | `0.5756` | `0.8660` | `0.0000` | `0.0000` | `212.12s` | `1.0606` |

- **`#5 / 16` overall (`0.860897` vs `#6` `marker` `0.860836`, `+0.000061`), `#4 / 16` on `NID` (`0.9090`), `#1 / 16` on speed (`0.666s` cold CLI — `16,196×` faster than `marker`), and `#1` among all Segment 2 lightweight parsers.**
- *Full machine-readable snapshots of Segment 1 leaderboards (`ParseBench v1` 158 rows, `ParseBench v2` 69 rows, `ExtractBench` 76 rows, `RD-TableBench` published scores) live in [bench/extra_leaderboards.json](bench/extra_leaderboards.json), with scope notes in [bench/extra_benchmarks.json](bench/extra_benchmarks.json):*
  - **`upstage/dp-bench`**: exact same 200 PDFs (`01030000000001..200.pdf`) as `opendataloader-bench` (not double-counted).
  - **`RD-TableBench`**: 1,000 Roboflow PNG scans wrapped as PDFs (`_png.rf.*.pdf`) — OCR/VLM domain.
  - **`ExtractBench`**: schema-guided PDF → JSON extraction requiring an LLM/agent (`bloodread` serves as the zero-cost Tier-0 front-end).
  - **`OmniDocBench` / `MDPBench`**: rendered/photographed page images (OCR/VLM Tier-1 domain).
  - **`DocLayNet`**: bounding-box layout object detection (`mAP`), not Markdown/AST parsing.

---

## Optimization Progress Log

| Version / Pass | Change | Verified Result |
|---|---|---|
| Core slimming | Moved `std.sys.Process` out of `src/main.blood` (kept in `src/router.blood`) | Native `--opt z`: `527.4 KB` → `364.1 KB` (`-31%`) |
| Passes 1–5 | Reusable scratch buffers, 8-byte index sort, zero-hash width table, `bytes_take_trimmed_str`, fast op dispatch | LLaMA allocs `38.1K → 18.7K` (`-50.9%`), `0 B` live at exit |
| `v0.1.0` | Indirect `/Contents`, collinear H/V rule merge, borderless solver, indirect `/Widths`, H-then-V XY-cut | 200-PDF `opendataloader-bench`: `0.7103 → 0.8165` (`#11/16`) |
| `v0.2.0` | `/CropBox` clipping, `gap_factor=0.58`, X-overlap caption split, chart reject, bold headings, un-ruled headers | `0.8165 → 0.8618` (`NID 0.9098`, `TEDS 0.7382`) |
| `v0.2.1` | Removed English drop-cap list; added lone-bullet merge, `[RFCxxxx]` guard, 2-tier `TJ` split | 400p holdout `sim_pymupdf 0.880 → 0.882`, `0.8605` (`#6/16`) |
| `v0.2.2` | `any_out` fast-check before `/CropBox` clone, short-label space restoration | LLaMA allocs `30.9K → 28.2K` (`-8.7%`), `0.8606` (`#6/16`) |
| `v0.3.0` | Universal `colspan`/`rowspan` HTML tables (PDF/HTML/DOCX/PPTX), Tier-1 wrapper, bindings, CI/CD, 1,220-PDF `pdf_oxide`-style showdown, `ParseBench v1`, fair `markitdown[all]` 114-file bench | `#1` Segment 2 on speed (`5.88×` faster vs warm `pdf_oxide`, `1,101/1,220` wins) & born-digital accuracy; `#5/16` globally (`0.860897`, `0.666s`) |
| **`v0.4.0`** | **100% per-block JSON `bbox` (`2,916/2,916`), font italic detection + opt-in `--styles` (`**bold**`/`*italic*`), `VERSION` sync** | **ODL bit-exact `0.860897` (`#5/16`), peak RSS `8.77 / 8.90 MB`, 400p holdout `841.8 ms` (`0.872`), `ParseBench v1` Formatting `18.30% → 23.82%` (`is_italic 0.31% → 21.47%`, `is_bold 17.21% → 26.08%`)** |
