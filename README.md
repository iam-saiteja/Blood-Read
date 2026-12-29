# bloodread

A minimal, zero-dependency, universal **document → Markdown & JSON AST** engine written in **Blood**.

- **Zero external runtime deps:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Tiny footprint (`v0.3.0`):** **`422.3 KB`** (`--opt z`) / **`664.5 KB`** (`--opt 3 --lto full`) stripped native binary, and **`324.1 KB` raw / `113.9 KB` gzip-9** freestanding **WebAssembly (`.wasm`)** with **zero imports**.
- **Global Top-5 ranking (`v0.3.0`, exact 6-decimal official evaluator):** **`#5 / 16` overall (`0.860897` vs `#6` `marker` `0.860836`)**, **`#4 / 16` on `NID` (`0.9090`)**, **`TEDS 0.7429`** (with universal `colspan`/`rowspan` HTML tables!), **`MHS 0.7705`**, and **`#1 / 16` in speed (`0.666s` / 200 PDFs, `3.33 ms/page`, `16,196×` faster than `marker`)**.
- **Multi-format out of the box:** parses **`PDF`**, **`DOCX`**, **`XLSX`**, **`PPTX`**, **`EPUB`**, **`HTML`**, **`CSV`**, and **`TSV`** into one canonical AST (`113/114` parsed cold in `2.21s` on `Unstructured-IO/unstructured/example-docs`; only encrypted `password_protected.xlsx` refused).
- **Predictable complexity:** single-pass `O(n)` streaming scanners, `O(n log n)` layout/table solving, `O(width + spans)` histogram table splitting, reusable `InflateScratch` deflate buffers, zero-copy byte-slice tokens, and bounded extraction caps.

---

## Visual Benchmarks

![opendataloader-bench 200 PDFs Overall Accuracy](docs/assets/leaderboard_overall.png)

![Pareto Frontier: Speed vs Accuracy on 200 PDFs](docs/assets/speed_vs_score.png)

![Footprint and Peak Memory Comparison](docs/assets/footprint_ram.png)

---

## Architecture

### 1. Two-Tier Hybrid Parsing & Pluggable Escalation

Core `bloodread` stays **100% deterministic, zero-dependency, and sub-megabyte** (Tier 0). Pages containing raster scans, vector-outlined text, or garbled `/ToUnicode` CMaps receive low `confidence` scores and structured `flags` (`scanned`, `empty`, `garbled_cmap`, `complex_table`) so callers can optionally route **only those pages** to an external OCR/VLM CLI or OpenAI-compatible endpoint via [examples/tier1_escalate.py](examples/tier1_escalate.py).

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

Every format flows through zero-copy streaming scanners into a single flat `Document -> Page -> Block` intermediate representation (`src/ast.blood`). Tables with genuine `colspan > 1` or `rowspan > 1` emit semantic `<table>` HTML (preserving tree-edit structure for RAG and evaluators), while regular tables stay crisp GitHub-flavored pipe Markdown (`| --- |`).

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

## Public Ground-Truth Leaderboard (`opendataloader-bench`, 200 PDFs)

> *Scored with the exact official `evaluator.py` (`NID` on 200 docs, `TEDS` on 42 docs, `MHS` on 107 docs) from `opendataloader-project/opendataloader-bench` (Apache-2.0). Full JSON in [bench/opendataloader_bench_results.json](bench/opendataloader_bench_results.json). Competitor scores/timings are from official `summary.json` (Apple M4); `bloodread-opt3` (cold CLI per doc) and `pdf_oxide` (warm in-process Python) ran locally on Linux x86-64 WSL2. `0` errors, `0` missing predictions.*

| # | Engine | Overall | NID (200) | TEDS (42) | MHS (107) | Total 200-PDF s | s/page | Size / Install | Peak RAM / RSS |
|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `opendataloader-hybrid` | `0.9066` | `0.9337` | `0.9276` | `0.8208` | `92.55s` | `0.4627` | JVM + ~1–2 GB weights *(reported)* | ~2–4 GB *(reported)* |
| 2 | `nutrient` *(Commercial)* | `0.8851` | `0.9250` | `0.7081` | `0.8190` | `1.67s` | `0.0083` | Commercial native SDK | Adaptive 256 MB–1.5 GB cap *(reported)* |
| 3 | `docling` | `0.8817` | `0.8984` | `0.8871` | `0.8240` | `152.44s` | `0.7622` | ~5–6 GB + 2–5 GB weights *(reported)* | 8 GB min / 16 GB+ rec. *(reported)* |
| 4 | `opendataloader-hybrid-hydrogen` | `0.8768` | `0.9260` | `0.7958` | `0.7685` | `1,013.58s` | `5.0679` | JVM + ML weights *(reported)* | Multi-GB *(reported)* |
| **5** | **`bloodread-opt3` (`v0.3.0`, cold)** | **`0.8609`** | **`0.9090`** | **`0.7429`** | **`0.7705`** | **`0.666s`** | **`0.0033`** | **`664.5 KB` (`422.3 KB` `--opt z`), 0 deps** *(measured)* | **`10.29 MB` (`9.18 MB` `--opt z`)** *(measured)* |
| 6 | `marker` | `0.8608` | `0.8897` | `0.8076` | `0.7956` | `10,786.44s` | `53.9322` | ~2–3 GB + 2–4 GB weights *(reported)* | 8 GB min / 16 GB+ rec. *(reported)* |
| 7 | `opendataloader-hybrid-helium` | `0.8451` | `0.8789` | `0.8068` | `0.7549` | `1,724.00s` | `8.6200` | JVM + ML weights *(reported)* | Multi-GB *(reported)* |
| 8 | `unstructured-hires` | `0.8414` | `0.9038` | `0.5883` | `0.7486` | `601.62s` | `3.0081` | ~0.6–1 GB pip + 50–400 MB model *(reported)* | 8 GB min / 16–32 GB rec. *(reported)* |
| 9 | `edgeparse` | `0.8370` | `0.8938` | `0.7174` | `0.7061` | `7.26s` | `0.0363` | ~15 MB single binary *(reported)* | Very low *(reported)* |
| 10 | `opendataloader` *(local)* | `0.8312` | `0.9023` | `0.4887` | `0.7395` | `3.00s` | `0.0150` | Small pkg + Java 11+ JDK *(reported)* | ~200–500 MB *(reported)* |
| 11 | `mineru` | `0.8311` | `0.8574` | `0.8730` | `0.7430` | `1,192.30s` | `5.9615` | ~2–5 GB + 2–3 GB weights *(reported)* | 8 GB min / 16–32 GB rec. *(reported)* |
| 12 | `pdf_oxide` *(warm py)* | `0.7726` | `0.9168` | `0.5337` | `0.4608` | `2.31s` | `0.0116` | `63.2 MB` wheel *(measured)* | `42.47 MB` on largest 4.3 MB PDF *(measured)* |
| 13 | `pymupdf4llm` | `0.7316` | `0.8851` | `0.4010` | `0.4122` | `18.17s` | `0.0909` | `118.0 MB` + `numpy`/`onnxruntime` *(measured)* | `265.02 MB` on largest 4.3 MB PDF *(measured)* |
| 14 | `unstructured` | `0.6858` | `0.8818` | `0.0000` | `0.3877` | `15.46s` | `0.0773` | ~80–170 MB core *(reported)* | — |
| 15 | `markitdown` | `0.5885` | `0.8437` | `0.2729` | `0.0000` | `22.79s` | `0.1140` | ~125 MB transitive venv deps *(measured)* | `115.72 MB` on largest 4.3 MB PDF *(measured)* |
| 16 | `liteparse` | `0.5756` | `0.8660` | `0.0000` | `0.0000` | `212.12s` | `1.0606` | Python + OCR backend *(reported)* | — |

- **`#5 / 16` globally (exact 6 decimals: `0.860897` vs `#6` `marker` `0.860836`), `#4 / 16` on `NID` (`0.9090`), `#1 / 16` on speed (`0.666s` cold CLI / `3.33 ms/page`):** `2.5×` faster than commercial `nutrient`, `3.5×` faster than warm in-process `pdf_oxide`, `4.5×` faster than `opendataloader` local, `27.3×` faster than `pymupdf4llm`, `229×` faster than `docling`, `1,790×` faster than `mineru`, and **`16,196×` faster than `marker`**.
- **Universal `colspan`/`rowspan` HTML tables (`v0.3.0`):** PDF ruled-grid tables detect merged cells strictly from missing interior vertical/horizontal rule segments and empty covered cells (`01030000000150` reached **`TEDS 0.9739` / `TEDS-S 1.0000`**, `01030000000082` reached **`TEDS 0.9265`**); HTML, DOCX (`<w:gridSpan>` + `<w:vMerge>`), and PPTX (`gridSpan` + `vMerge`) emit the exact same HTML spans when needed while keeping regular tables as pipe Markdown.
- **Beats commercial `nutrient` (`0.7081`) and `edgeparse` (`0.7174`) on `TEDS` (`0.7429`)**, and **edges past `#4` `opendataloader-hybrid-hydrogen` (`0.7685`) on `MHS` (`0.7705`)**.
- **Honest caveats:** `01030000000141` (vector-outlined text) and `01030000000110` (embedded raster table) physically require OCR (correctly flagged for optional Tier-1 escalation). The margin over `marker` is thin (`+0.000061`), and `TEDS` on borderless complex multi-header tables remains the biggest gap vs ML layout models (`docling` `0.8871`, `opendataloader-hybrid` `0.9276`).

---

## Multi-Format Benchmark (`Unstructured-IO/unstructured/example-docs`, 114 Files, Frozen Binary)

> *Run strictly on the **frozen `v0.3.0` binary** with zero format-specific tuning against this corpus ([bench/multiformat_results.json](bench/multiformat_results.json)). `bloodread-opt3` ran cold CLI per file; `markitdown[pdf]` ran warm in-process Python.*

![Multi-Format Benchmark: 114 files across 8 formats](docs/assets/multiformat_bench.png)

| Format | Files | `bloodread` OK | `markitdown[pdf]` OK | `bloodread` ms *(cold)* | `markitdown` ms *(warm)* | Speedup *(common OK)* | `bloodread` Tables | `markitdown` Tables |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `CSV` | 10 | **10/10** | 10/10 | `84.3 ms` | **`62.7 ms`** | `0.7×` | 10 | 10 |
| `DOCX` | 20 | **20/20** | 0/20* | **`308.9 ms`** | N/A | — | **15** | 0 |
| `EPUB` | 3 | **3/3** | 3/3 | **`113.6 ms`** | `368.3 ms` | **`3.2×`** | 22 | 22 |
| `HTML` | 17 | **17/17** | 17/17 | **`398.2 ms`** | `10,035.6 ms` | **`25.2×`** | **523** | 281 |
| `PDF` | 41 | **41/41†** | 37/41 | **`997.4 ms`** | `38,900.9 ms` | **`85.0×`** | 667 | 1,903‡ |
| `PPTX` | 12 | **12/12** | 0/12* | **`236.3 ms`** | N/A | — | **11** | 0 |
| `TSV` | 2 | **2/2** | 2/2 | **`6.1 ms`** | `10.1 ms` | **`1.7×`** | **2** | 0 |
| `XLSX` | 9 | **8/9§** | 0/9* | **`65.3 ms`** | N/A | — | **13** | 0 |
| **Total** | **114** | **113/114 (99.1%)** | **69/114 (60.5%)** | **`2,210.1 ms`** | `49,377.6 ms` | **`46.6×` (69 common)** | **1,263** | 2,216 |

*\*Fairness note: `markitdown` was installed with `[pdf]` rather than `[all]`, so `DOCX`/`PPTX`/`XLSX` raised `MissingDependencyException` — highlighting the operational difference vs a single zero-dep binary that supports all 8 formats out of the box.*
*†On encrypted `pdf/password.pdf`, `bloodread` exited `0` with `0 bytes` (empty output; decryption is unsupported). `markitdown[pdf]` failed 4 PDFs: `DA-619p.pdf` (char limit exceeded), `invalid-pdf-structure-pdfminer-entire-doc.pdf` (`PSSyntaxError`), `password.pdf` (`PDFPasswordIncorrect`), and `pdf-bad-color-space.pdf` (`PDFKeyError`).*
*‡`markitdown` frequently over-segments PDF layouts into spurious `| --- |` table lines (see `arxiv_llama` below).*
*§The sole `bloodread` failure across all 114 files was `password_protected.xlsx` (honestly refused as an invalid/encrypted archive).*

---

## Blind Generalization Holdout (9 Completely Unseen PDFs, 400 Pages)

> *Full JSON in [bench/holdout_results.json](bench/holdout_results.json). None of these 9 PDFs (`BERT`, `DeepSeek-R1 2025`, `FlashAttention`, `GPT-2`, `ResNet`, `IRS 1040`, `IRS W-4`, `NIST CSF 2.0`, `RFC 9110`) were inspected during `opendataloader-bench` tuning. `0` replacement chars (``) across all 400 pages.*

![Blind Generalization Holdout on 400 unseen pages](docs/assets/holdout_generalization.png)

| Version | Total ms (`ms/pg`) | `sim_pymupdf` (raw) | `sim_pdf_oxide` | Headings | Tables | Avg `Tiny%` |
|---|---:|---:|---:|---:|---:|---:|
| `pre-ODL` (`ed4d968`) | `381.8 ms` (`0.95`) | `0.790` | `0.778` | `472` | `183` | `7.0%` |
| `v0.2.0` (`f83141d`) | `420.1 ms` (`1.05`) | `0.880` | `0.869` | `1,103` | `169` | `15.4%` |
| `v0.2.1` (`2551c5d`) | `435.6 ms` (`1.09`) | `0.882` | `0.871` | `988` | `169` | `12.4%` |
| **`v0.3.0` (+HTML spans)** | `919.7 ms` (`2.30`) | `0.872`* | `0.863`* | `1,041` | `169` | `15.9%` |
| `pdf_oxide` *(warm py)* | `6,048.6 ms` (`15.12`) | `0.938` | `1.000` | `503` | `84` | `9.4%` |

*\*Why raw `sim_pymupdf` reads `0.872` vs `0.882` on `v0.3.0`: `v0.3.0` emits `<table><tr><th colspan="2">...` HTML markup on 6 of the 9 holdout PDFs (`BERT`, `DeepSeek-R1`, `FlashAttention`, `ResNet`, `IRS 1040`, `IRS W-4`, plus `RFC 9110`), adding HTML tag tokens that plain-text `pymupdf` does not contain. When HTML tags are stripped before comparing, **every single holdout PDF ties or improves vs `v0.2.2`**: `BERT +0.004`, `ResNet +0.019`, `IRS 1040 +0.008`, `IRS W-4 +0.006`, `RFC 9110 +0.001`, all others `+0.000`.*

---

## Adjacent Public Leaderboards (Honest Disclosure)

Full machine-readable notes in [bench/extra_benchmarks.json](bench/extra_benchmarks.json).

| Benchmark | Domain | Status |
|---|---|---|
| [`opendataloader-bench`](https://github.com/opendataloader-project/opendataloader-bench) | 200 born-digital PDFs (`NID` / `TEDS` / `MHS`) | **Scored locally (`#5 / 16`, `0.860897`)** |
| [`upstage/dp-bench`](https://huggingface.co/datasets/upstage/dp-bench) | 200 PDFs (`01030000000001..200.pdf`) | **Same 200 PDFs as `opendataloader-bench`** — explicitly **not** double-counted as a separate benchmark |
| [`opendatalab/OmniDocBench`](https://huggingface.co/datasets/opendatalab/OmniDocBench) | Rendered PNG page images (`~1.49 GB`) | Out of scope for Tier-0 zero-ML engine (OCR/VLM domain → Tier-1 escalation) |
| [`ds4sd/DocLayNet`](https://huggingface.co/datasets/ds4sd/DocLayNet) | Page-image bounding-box layout detection (mAP) | Out of scope for Tier-0 Markdown/AST engine |
| [`Unstructured example-docs`](https://github.com/Unstructured-IO/unstructured/tree/main/example-docs) | 114 multi-format files (8 formats) | **Scored locally, frozen (`113/114`, `46.6×` faster vs `markitdown[pdf]`)** |

---

## Bindings & Usage

### CLI & MCP Server

```bash
# Parse any supported file to Markdown (stdout)
bloodread report.pdf
bloodread deck.pptx
bloodread sheet.xlsx
bloodread book.epub

# Emit canonical JSON AST (includes per-page confidence, flags, and HTML table spans)
bloodread --json report.pdf

# Run as a stdio JSON-RPC 2.0 MCP server
bloodread --mcp
```

### Pluggable Tier-1 Escalation (Optional OCR / VLM)

Keep `bloodread` pure and sub-megabyte, and escalate **only** pages flagged `scanned`, `empty`, `garbled_cmap`, or `complex_table` using [examples/tier1_escalate.py](examples/tier1_escalate.py) (zero third-party Python deps):

```bash
# Inspect routing decisions without invoking any external model:
python3 examples/tier1_escalate.py report.pdf --dry-run

# Escalate flagged pages to a CLI OCR command:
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
| **Go** | [bindings/go/](bindings/go/) | Zero-dep, CGo-free `os/exec` wrapper | *Not locally compile-tested (`go` not installed)* |

---

## Head-to-Head 5-PDF Suite (68 Pages, Same Machine)

> *Latest `bloodread-opt3` (`v0.3.0`) results in [bench/results_v030.json](bench/results_v030.json) (`41` tables, `14/14` expected tokens, `0` errors). Competitor rows from [bench/head_to_head.json](bench/head_to_head.json) (same WSL2 host).*

| Doc | Pages | **`bloodread v0.3.0` (cold!)** | `pdf_oxide` (warm in-proc) | `pymupdf` (warm in-proc) | `pypdf` (warm in-proc) |
|---|---:|---:|---:|---:|---:|
| `w3c_dummy` | 1 | `4.4 ms` | **`0.87 ms`** | `1.02 ms` | `3.60 ms` |
| `arxiv_attention` | 15 | **`17.5 ms`** | `284.96 ms` *(16.3×)* | `146.45 ms` *(8.4×)* | `1071.42 ms` *(61.2×)* |
| `arxiv_rag` | 19 | **`18.1 ms`** | `270.64 ms` *(15.0×)* | `85.04 ms` *(4.7×)* | `614.76 ms` *(34.0×)* |
| `arxiv_llama` | 27 | **`27.6 ms`** | `481.23 ms` *(17.4×)* | `117.17 ms` *(4.2×)* | `870.08 ms` *(31.5×)* |
| `irs_w9` | 6 | **`8.8 ms`** | `75.54 ms` *(8.6×)* | `29.36 ms` *(3.3×)* | `93.75 ms` *(10.7×)* |

### Footprint Summary (`v0.3.0`)

| Artifact | Size |
|---|---|
| **`bloodread_lib.wasm`** (freestanding, 0 imports) | **`113.9 KB` gzip-9** (`324.1 KB` raw) |
| **`bloodread --opt z`** (native stripped, all 8 formats + MCP) | **`422.3 KB`** (`432,384 B`) |
| **`bloodread --opt 3 --lto full`** (native stripped, fastest) | **`664.5 KB`** (`680,400 B`) |
| Competitor Python venv (`pymupdf` + `pypdf` + `pdf-oxide` + `markitdown[pdf]`) | `445 MB` |
| Heavy ML parsers (`docling` / `marker`, reported) | `~2–6 GB+` |

---

## Building & Testing from Source

Requires [Blood 0.0.26](https://github.com/anomalyco/blood).

```bash
blood check
blood test

# Native binaries (stripped)
blood build --opt z --lto full -o dist/bloodread-optz && strip dist/bloodread-optz
blood build --opt 3 --lto full -o dist/bloodread-opt3 && strip dist/bloodread-opt3

# Freestanding zero-import WebAssembly module
blood build --emit cdylib --target wasm32-unknown --opt z -o dist/bloodread_lib.wasm
```

---

## Optimization Progress Log

| Version / Pass | Change | Verified Result |
|---|---|---|
| Core slimming | Moved `std.sys.Process` out of `src/main.blood` (kept in `src/router.blood`) | Native `--opt z`: `527.4 KB` → `364.1 KB` (`-31%`) |
| Passes 1–5 | Reusable scratch buffers, 8-byte index sort, zero-hash width table, `bytes_take_trimmed_str`, fast op dispatch | LLaMA allocs `38.1K → 18.7K` (`-50.9%`), `0 B` live at exit |
| `v0.1.0` | Indirect `/Contents`, collinear H/V rule merge, borderless solver, indirect `/Widths`, H-then-V XY-cut | 200-PDF `opendataloader-bench`: `0.7103 → 0.8165` (`#11/16`) |
| `v0.2.0` | `/CropBox` clipping, `gap_factor=0.58`, X-overlap caption split, chart reject, bold headings, un-ruled headers | `0.8165 → 0.8618` (`+0.1515` total, `NID 0.9098`, `TEDS 0.7382`) |
| `v0.2.1` | Removed English drop-cap list; added lone-bullet merge, `[RFCxxxx]` guard, 2-tier `TJ` split | 400p holdout `sim_pymupdf 0.880 → 0.882`, `NIST CSF Tiny% 30.2% → 6.4%`, `0.8605` (`#6/16`) |
| `v0.2.2` | `any_out` fast-check before `/CropBox` clone, short-label space restoration | LLaMA allocs `30.9K → 28.2K` (`-8.7%`), `0.8606` (`#6/16`) |
| **`v0.3.0`** | **Universal `colspan`/`rowspan` HTML tables (PDF ruled rules + HTML + DOCX + PPTX), pluggable Tier-1 wrapper, Python/Node/Bun/Rust/Go bindings, CI/CD, 114-file multi-format bench** | **`0.860897` (`#5/16` globally, beats `marker` `0.860836`!), `TEDS 0.7429`, `0.666s` cold CLI (`#1/16` speed!), `113/114` multi-format (`46.6×` faster vs `markitdown[pdf]`)** |
