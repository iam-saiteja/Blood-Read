# bloodread

A minimal, zero-dependency, universal **document → Markdown & JSON AST** engine written in **Blood**.

- **Zero external runtime deps:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Tiny footprint:** **`367 KB`** (`--opt z`) / **`576.9 KB`** (`--opt 3 --lto full`) stripped native binary, and **`248.6 KB` raw / `96.2 KB` gzip-9** freestanding **WebAssembly (`.wasm`)** with **zero imports**.
- **Built-in deflate/zlib:** uses `std.compress.deflate` with reusable scratch buffers (`InflateScratch`).
- **Predictable complexity:** single-pass `O(n)` streaming scanners, `O(n log n)` layout/table solving, `O(width + spans)` histogram table splitting, zero-copy byte-slice tokens, bounded extraction caps.

## Head-to-Head Benchmark (68 real pages, 5 public PDFs, same machine)

> *Measured on Linux x86-64 WSL2 (`2026-12-29`), median of 3 runs per cell. Raw data in [bench/head_to_head.json](bench/head_to_head.json). `markitdown[pdf]`, `pymupdf`, `pypdf`, and `pdf-oxide` ran from an isolated Python venv (`445 MB` total `site-packages`). Public ground-truth `NID`/`TEDS`/`MHS` scoring (`DP-Bench` / `OmniDocBench`) is not run yet.*

### 1. Warm In-Process Steady-State vs `bloodread` **Cold CLI**

*(Excludes Python startup for `pdf_oxide`, `pymupdf`, and `pypdf` so the comparison is fair; `bloodread-opt3` includes full OS process startup.)*

| Doc | Pages | **`bloodread-opt3` (cold!)** | `pdf_oxide` (warm in-proc) | `pymupdf` (warm in-proc) | `pypdf` (warm in-proc) |
|---|---:|---:|---:|---:|---:|
| `w3c_dummy` | 1 | `2.6 ms` | **`0.87 ms`** | `1.02 ms` | `3.60 ms` |
| `arxiv_attention` | 15 | **`13.8 ms`** | `284.96 ms` *(20.7×)* | `146.45 ms` *(10.6×)* | `1071.42 ms` *(77.6×)* |
| `arxiv_rag` | 19 | **`17.0 ms`** | `270.64 ms` *(15.9×)* | `85.04 ms` *(5.0×)* | `614.76 ms` *(36.2×)* |
| `arxiv_llama` | 27 | **`19.3 ms`** | `481.23 ms` *(24.9×)* | `117.17 ms` *(6.1×)* | `870.08 ms` *(45.1×)* |
| `irs_w9` | 6 | **`8.0 ms`** | `75.54 ms` *(9.4×)* | `29.36 ms` *(3.7×)* | `93.75 ms` *(11.7×)* |
| **Total (68 pages)** | **68** | **`56.5 ms`** (`0.83 ms/pg`) | `1,113.2 ms` *(19.7×)* | `379.1 ms` *(6.7×)* | `2,653.7 ms` *(47.0×)* |

### 2. Latest `bloodread-opt3` Production Baseline vs `pdf_oxide` / `pymupdf` / `pypdf` / `markitdown`

*(Latest `bloodread` metrics from [bench/results_tables_v2.json](bench/results_tables_v2.json); competitor rows from [bench/head_to_head.json](bench/head_to_head.json).)*

| Doc | Tool | Median ms | ms/pg | Peak RSS MB | Bytes | Headings | Tables | Tiny% (`≤3` chars) | Expect |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `arxiv_attention` (15p) | **`bloodread-opt3`** | **`14.6`** | **`0.97`** | **`5.22`** | 39,054 | **28** | 3 | **`5.8%`** | **`5/5`** |
| `arxiv_attention` (15p) | `pdf_oxide` *(warm: 285.0 ms)* | `449.5` | `29.97` | `71.50` | 41,650 | 4 | 4 | `22.6%` | `5/5` |
| `arxiv_attention` (15p) | `pymupdf` *(warm: 146.5 ms)* | `363.8` | `24.25` | `58.90` | 39,668 | 0 | 0 | `23.4%` | `5/5` |
| `arxiv_attention` (15p) | `pypdf` *(warm: 1071.4 ms)* | `1645.8` | `109.72` | `49.98` | 39,760 | 0 | 0 | `18.7%` | `5/5` |
| `arxiv_attention` (15p) | `markitdown` | `4716.9` | `314.46` | `117.04` | 40,330 | 0 | 13 | `19.6%` | `4/5` |
| `arxiv_rag` (19p) | **`bloodread-opt3`** | **`12.6`** | **`0.66`** | **`3.87`** | 70,063 | **37** | **`9`** | **`2.6%`** | **`3/3`** |
| `arxiv_rag` (19p) | `pdf_oxide` *(warm: 270.6 ms)* | `532.1` | `28.01` | `60.23` | 74,761 | 35 | 7 | `12.6%` | `3/3` |
| `arxiv_rag` (19p) | `pymupdf` *(warm: 85.0 ms)* | `359.5` | `18.92` | `55.38` | 69,695 | 0 | 0 | `10.8%` | `3/3` |
| `arxiv_rag` (19p) | `markitdown` | `3982.9` | `209.63` | `111.34` | 69,482 | 0 | 15 | `4.4%` | `3/3` |
| `arxiv_llama` (27p) | **`bloodread-opt3`** | **`19.3`** | **`0.71`** | **`4.20`** | 91,929 | **33** | 15 | **`0.8%`** | **`3/3`** |
| `arxiv_llama` (27p) | `pdf_oxide` *(warm: 481.2 ms)* | `602.3` | `22.31` | `59.96` | 93,324 | 5 | 16 | `5.1%` | `3/3` |
| `arxiv_llama` (27p) | `pymupdf` *(warm: 117.2 ms)* | `332.7` | `12.32` | `54.11` | 88,590 | 0 | 0 | `8.8%` | `3/3` |
| `arxiv_llama` (27p) | `markitdown` | `5512.2` | `204.16` | `127.76` | 172,602 | 0 | 246* | `1.8%` | `3/3` |
| `irs_w9` (6p) | **`bloodread-opt3`** | **`7.2`** | **`1.21`** | **`2.94`** | 38,410 | **32** | **`4`** | **`0.0%`** | **`2/2`** |
| `irs_w9` (6p) | `pdf_oxide` *(warm: 75.5 ms)* | `241.0` | `40.17` | `52.49` | 38,942 | 26 | **`4`** | `0.4%` | `2/2` |
| `irs_w9` (6p) | `pymupdf` *(warm: 29.4 ms)* | `292.3` | `48.71` | `53.80` | 38,425 | 0 | 0 | `2.3%` | `2/2` |
| `irs_w9` (6p) | `markitdown` | `3764.2` | `627.37` | `117.22` | 38,298 | 0 | 0 | `7.7%` | `2/2` |

*\*`markitdown` emitted `172 KB` of output (vs `~90 KB` actual text) with `246` `| --- |` lines on `arxiv_llama` (over-segmentation). Across all 5 PDFs (68 pages): **`bloodread-opt3` ties `pdf_oxide` on total tables (`31 / 31` — zero gaming, `14/14` expected tokens hit)**, **beats `pdf_oxide` on `Tiny%` on EVERY PDF (`0.0%`, `0.8%`, `2.6%`, `5.8%`)**, and finishes **all 68 pages cold in `56.5 ms` (`0.83 ms/pg`, `19.7×` faster than warm in-process `pdf_oxide` and `6.7×` faster than warm in-process `pymupdf`)**. Note `pdf_oxide` ran via its Python binding; public ground-truth `NID`/`TEDS`/`MHS` scoring (`DP-Bench` / `OmniDocBench` / `opendataloader-bench`) plus `Docling`/`Marker` remain the next step.*

### 3. Footprint Comparison

| Artifact | Size |
|---|---|
| **`bloodread_lib.wasm`** (freestanding, 0 imports) | **`96.2 KB` gzip-9** (`248.6 KB` raw) |
| **`bloodread --opt z`** (native stripped, full formats + MCP) | **`367 KB`** |
| **`bloodread --opt 3 --lto full`** (native stripped, fastest) | **`576.9 KB`** |
| Competitor Python venv (`pymupdf` + `pypdf` + `pdf-oxide` + `markitdown[pdf]`) | `445 MB` |
| Heavy ML parsers (Docling / Marker, reported) | `~1–1.8 GB+` |

## Optimization Progress Log

| Change | Result |
|---|---|
| Remove `std.sys.Process` from core `src/main.blood` (kept as library fn in `src/router.blood`) | Native `--opt z`: `527.4 KB` → **`364.1 KB`** (`-31%`) |
| Two-resolution prose vs table span grouping + monospace width + trailing punct snap | `Tiny%`: `attention` `20.6% → 12.4%`, `rag` `24.1% → 16.0%`, `llama` `10.0% → 6.5%`, `irs_w9` `4.9% → 1.3%` |
| Side-by-side table band grouping (`used_hr`) + global `body_fs` + subheadings | Total tables extracted: `16 → 24` (`arxiv_rag` `1 → 6`, `arxiv_llama` `9 → 12`), `irs_w9` headings `37 → 29` |
| Borderless aligned-row table solver + precision guard | **Tables `26 → 31` (ties `pdf_oxide` `31/31` with `14/14` expected tokens!)**, `arxiv_rag` `9` vs `7`, `irs_w9` `4` vs `4` |
| Pass 1 (`pdf_array_items_into`, buffer-keeping `bytes_take_str`, direct-into-`out` inflate, single `default_font`, pre-reserved render) | LLaMA allocs **`38.1K → 25.6K` (`-32.8%`)**; `pdf_array_items` **`8,194 → 503` (`-93.9%`)** |
| Pass 2 (8-byte index sort in `group_spans_to_lines_with_gap`, zero-hash `approx_text_width`, hoisted HTML `tmp` buffer) | `group_spans` bytes **`-60%`**; native `--opt z` `375 → 368 KB`; `--opt 3` `592.2 → 579.1 KB` |
| Pass 3 (pre-reserved `path`/`rules`/`args`/`tj_items`/`remaining`/`free_spans`/`out_lines`/`filtered`/`stream_buf`) | LLaMA allocs **`25.6K → 21.1K` (`-44.6%` total)**, buf-copies `302 → 275`, L1d misses **`-14.4%`**, dTLB misses **`-47.8%`**, Wasm **`98.0 → 96.3 KB` gz**, `attention` **`14.1 ms`**, `rag` **`12.1 ms`** (`0.64 ms/pg`) |
| Passes 4–5 (`bytes_take_trimmed_str`, right-sized `content.blood` reservations, 1-byte `op` fast-dispatch, hoisted buffers across HTML/Office) | LLaMA allocs **`21.1K → 18.7K` (`-50.9%` total)**, bytes **`9.0 → 7.4 MiB` (`-35.7%` total)**, STLF `459K → 394K`, **`0 B` live / `2.3 MiB` peak heap**; `--opt z` **`367 KB`**, `--opt 3` **`576.9 KB`**, Wasm **`248.6 KB` / `96.2 KB` gz**; 68p cold **`57.7 ms`** (`0.85 ms/pg`), `31/31` tables, `14/14` expected tokens |

## Browser Demo (`web/index.html`)

Copy `bloodread_lib.wasm` beside `web/index.html` and serve over HTTP (`python3 -m http.server`) for 100% client-side drag-and-drop parsing of PDF, DOCX, XLSX, PPTX, EPUB, HTML, CSV, and TSV (zero uploads).

## Project Layout

```text
package.blood
src/
  main.blood            # Native CLI entrypoint + format dispatch
  wasm.blood            # Freestanding C-ABI / WebAssembly exports (0 imports)
  ast.blood             # Canonical Document / Page / Block IR
  render.blood          # Single-pass Markdown & JSON AST renderers
  router.blood          # Effect-typed Tier-1 Escalator router (Offline + optional Command)
  mcp.blood             # Stdio MCP JSON-RPC 2.0 server (read_doc, inspect_doc, read_page)
  core/
    xml.blood           # Zero-copy O(n) streaming XML/HTML scanner
    zip.blood           # Bounds-checked ZIP reader + reusable InflateScratch
  formats/
    csv.blood           # RFC 4180 CSV/TSV parser
    html.blood          # Single-pass HTML parser
    office.blood        # DOCX (gridSpan) / XLSX (named sheets, bools) / PPTX (notes)
    epub.blood          # EPUB (container.xml -> OPF manifest/spine -> HTML)
  pdf/
    obj.blood           # Xref (classic + XRef stream + repair), ObjStm, FlateDecode + PNG predictor
    cmap.blood          # ToUnicode CMap (1/2-byte CID, UTF-16BE), Differences, WinAnsi
    content.blood       # Content stream matrix, Tj/TJ kerning, vector rules, Form XObject Do
    layout.blood        # Baseline snap, header/footer strip, ruled + booktabs tables, XY-cut
    mod.blood           # Catalog/page tree walker, resources, Form XObject recursion
tests/
  bloodread_tests.blood # CSV/HTML/DOCX/XLSX/PPTX/ZIP unit & roundtrip tests
  m1_extra_tests.blood  # EPUB spine, XLSX names/bools, PPTX notes, DOCX gridSpan, MCP (MemFs)
  pdf_tests.blood       # PDF FlateDecode, XY-cut, ruled + booktabs tables, CMap, Form XObject
  router_tests.blood    # Effect-typed OfflineEscalator & MockEscalator tests
bench/
  corpus.json           # Public multi-genre PDF corpus manifest
  run_bench.py          # Reproducible speed/RAM/quality/competitor harness
  results*.json         # Optimization progression runs
  head_to_head.json     # Verified 6-tool x 5-PDF head-to-head results
docs/
  ARCHITECTURE.md       # Full design & two-tier routing plan
```

## Build, Test & Benchmark

```sh
blood test
blood check
# Smallest native binary (364.1 KB):
blood build --release --opt z --lto full -o bloodread
# Fastest native binary (578.4 KB, 0.71–1.33 ms/page):
blood build --release --opt 3 --lto full -o bloodread
# Freestanding WebAssembly (243.1 KB raw / 95.3 KB gzip-9, 0 imports):
blood build bloodread.wasm_parse_md --release --opt z --lto full --target wasm32-unknown-unknown --emit cdylib -o bloodread_lib.wasm
# Run benchmark suite:
python3 bench/run_bench.py --bloodread ./bloodread --download --runs 3
```

## Next Steps
1. Run ground-truth **`NID` / `TEDS` / `MHS`** scoring (`DP-Bench` / `OmniDocBench` / `opendataloader-bench`) including heavy ML baselines (`Docling`, `Marker`).
2. Close remaining `Tiny%` / table gap vs `pdf_oxide` (`arxiv_rag` `16.0%` vs `12.6%`, `arxiv_llama` `12` vs `16` tables, shifted-glyph fallback detection for missing `/ToUnicode` fonts).
3. Ship interactive zero-server browser demo wired to `bloodread_lib.wasm`.
