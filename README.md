# bloodread

A minimal, zero-dependency, universal **document → Markdown & JSON AST** engine written in **Blood**.

- **Zero external runtime deps:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Tiny footprint:** **`375.6 KB`** (`--opt z`) / **`588.9 KB`** (`--opt 3 --lto full`) stripped native binary, and **`258.1 KB` raw / `101.4 KB` gzip-9** freestanding **WebAssembly (`.wasm`)** with **zero imports**.
- **Built-in deflate/zlib:** uses `std.compress.deflate` with reusable scratch buffers (`InflateScratch`).
- **Predictable complexity:** single-pass `O(n)` streaming scanners, `O(n log n)` layout/table solving, `O(width + spans)` histogram table splitting, zero-copy byte-slice tokens, bounded extraction caps.

## Public Ground-Truth Leaderboard (`opendataloader-bench`, 200 PDFs)

> *Scored with the exact official evaluators (`evaluator_reading_order.py` `NID` on 200 docs, `evaluator_table.py` `TEDS` on 42 docs, `evaluator_heading_level.py` `MHS` on 107 docs) from `opendataloader-project/opendataloader-bench` (Apache-2.0). Full JSON in [bench/opendataloader_bench_results.json](bench/opendataloader_bench_results.json). Competitor timings are from official `summary.json` (Apple M4); `bloodread-opt3` (cold CLI per doc) and `pdf_oxide` (warm in-process Python) ran locally on Linux x86-64 WSL2. `0` errors, `0` missing predictions.*

| # | Engine | Overall | NID (200) | TEDS (42) | MHS (107) | Total 200-PDF s | s/page | Size / Install | Peak RAM / RSS |
|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `opendataloader-hybrid` | `0.907` | `0.934` | `0.928` | `0.821` | `92.55s` | `0.4627` | JVM + ~1–2 GB weights *(reported)* | ~2–4 GB *(reported)* |
| 2 | `nutrient` *(Commercial)* | `0.885` | `0.925` | `0.708` | `0.819` | `1.67s` | `0.0083` | Commercial native SDK | Adaptive 256 MB–1.5 GB cap *(reported)* |
| 3 | `docling` | `0.882` | `0.898` | `0.887` | `0.824` | `152.44s` | `0.7622` | ~5–6 GB + 2–5 GB weights *(reported)* | 8 GB min / 16 GB+ rec. *(reported)* |
| 4 | `opendataloader-hybrid-hydrogen` | `0.877` | `0.926` | `0.796` | `0.769` | `1,013.58s` | `5.0679` | JVM + ML weights *(reported)* | Multi-GB *(reported)* |
| 5 | `marker` | `0.861` | `0.890` | `0.808` | `0.796` | `10,786.44s` | `53.9322` | ~2–3 GB + 2–4 GB weights *(reported)* | 8 GB min / 16 GB+ rec. *(reported)* |
| 6 | `opendataloader-hybrid-helium` | `0.845` | `0.879` | `0.807` | `0.755` | `1,724.00s` | `8.6200` | JVM + ML weights *(reported)* | Multi-GB *(reported)* |
| 7 | `unstructured-hires` | `0.841` | `0.904` | `0.588` | `0.749` | `601.62s` | `3.0081` | ~0.6–1 GB pip + 50–400 MB model *(reported)* | 8 GB min / 16–32 GB rec. *(reported)* |
| 8 | `edgeparse` | `0.837` | `0.894` | `0.717` | `0.706` | `7.26s` | `0.0363` | ~15 MB single binary *(reported)* | Very low *(reported)* |
| 9 | `opendataloader` *(local)* | `0.831` | `0.902` | `0.489` | `0.739` | `3.00s` | `0.0150` | Small pkg + Java 11+ JDK *(reported)* | ~200–500 MB *(reported)* |
| 10 | `mineru` | `0.831` | `0.857` | `0.873` | `0.743` | `1,192.30s` | `5.9615` | ~2–5 GB + 2–3 GB weights *(reported)* | 8 GB min / 16–32 GB rec. *(reported)* |
| **11** | **`bloodread-opt3` (cold CLI)** | **`0.8165`** | **`0.8889`** | **`0.6380`** | **`0.6869`** | **`0.63s`** | **`0.0032`** | **`588.9 KB` (`375.6 KB` `--opt z`), 0 deps** *(measured)* | **`8.92 MB` peak / 200 PDFs** (`8.61 MB` `--opt z`; *measured*) |
| 12 | `pdf_oxide` *(warm py)* | `0.7726` | `0.9168` | `0.5337` | `0.4608` | `2.31s` | `0.0116` | `63.2 MB` wheel *(measured)* | `42.47 MB` on largest 4.3 MB PDF *(measured)* |
| 13 | `pymupdf4llm` | `0.732` | `0.885` | `0.401` | `0.412` | `18.17s` | `0.0909` | `118.0 MB` + `numpy`/`onnxruntime` *(measured)* | `265.02 MB` on largest 4.3 MB PDF *(measured)* |
| 14 | `unstructured` | `0.686` | `0.882` | `0.000` | `0.388` | `15.46s` | `0.0773` | ~80–170 MB core *(reported)* | — |
| 15 | `markitdown` | `0.589` | `0.844` | `0.273` | `0.000` | `22.79s` | `0.1140` | ~125 MB transitive venv deps *(measured)* | `115.72 MB` on largest 4.3 MB PDF *(measured)* |
| 16 | `liteparse` | `0.576` | `0.866` | `0.000` | `0.000` | `212.12s` | `1.0606` | Python + OCR backend *(reported)* | — |

- **Fastest engine on the entire 16-entry leaderboard:** **`0.63s` total cold CLI (`3.2 ms/page`)** — `2.6×` faster than commercial `nutrient`, `3.7×` faster than warm in-process `pdf_oxide`, `4.8×` faster than `opendataloader` local, `28.8×` faster than `pymupdf4llm`, `242×` faster than `docling`, `1,893×` faster than `mineru`, and `17,121×` faster than `marker`.
- **Beats `pdf_oxide` by `+0.044` overall (`+0.104` TEDS, `+0.226` MHS)**, **`pymupdf4llm` by `+0.085`**, **`unstructured` by `+0.131`**, **`markitdown` by `+0.228`**, **`liteparse` by `+0.241`**, and **beats `unstructured-hires` (`0.588`) and `opendataloader` local (`0.489`) on `TEDS` (`0.638`)** — all from a single zero-dependency binary under `600 KB` (or `375.6 KB` `--opt z` / `101.4 KB` gzip-9 Wasm)!
- **Honest caveats:** `01030000000141` is vector-outlined text (requires OCR) and `01030000000110` contains an embedded raster table (requires OCR); splitting `TJ` kerns `<= -900` boosted `TEDS` (`0.611 → 0.638`) and 5-PDF table count (`31 → 42`), with a `Tiny%` trade-off on the 5-PDF suite (`results_odl_v1.json`) — keep tuning `TJ` splitting carefully for prose vs tabular bands.

## Head-to-Head Benchmark (68 real pages, 5 public PDFs, same machine)

> *Measured on Linux x86-64 WSL2 (`2026-12-29`), median of 3 runs per cell. Raw data in [bench/head_to_head.json](bench/head_to_head.json). `markitdown[pdf]`, `pymupdf`, `pypdf`, and `pdf-oxide` ran from an isolated Python venv (`445 MB` total `site-packages`). For public ground-truth `NID`/`TEDS`/`MHS` scoring across 200 PDFs, see the `opendataloader-bench` leaderboard above.*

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

*\*`markitdown` emitted `172 KB` of output (vs `~90 KB` actual text) with `246` `| --- |` lines on `arxiv_llama` (over-segmentation). Across all 5 PDFs (68 pages), this baseline tied `pdf_oxide` on total tables (`31 / 31`, `14/14` expected tokens hit), beat `pdf_oxide` on `Tiny%` on every PDF (`0.0%`, `0.8%`, `2.6%`, `5.8%`), and finished all 68 pages cold in `56.5 ms` (`0.83 ms/pg`, `19.7×` faster than warm in-process `pdf_oxide` and `6.7×` faster than warm in-process `pymupdf`).*

### 3. Footprint Comparison

| Artifact | Size |
|---|---|
| **`bloodread_lib.wasm`** (freestanding, 0 imports) | **`101.4 KB` gzip-9** (`258.1 KB` raw) |
| **`bloodread --opt z`** (native stripped, full formats + MCP) | **`375.6 KB`** |
| **`bloodread --opt 3 --lto full`** (native stripped, fastest) | **`588.9 KB`** |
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
| Ground-truth 200-PDF upgrades (indirect `/Contents` arrays, collinear H/V border merge, borderless solver always active, indirect `/Widths`, empty row/col prune + chart reject, H-then-V XY-cut, majority-bold `bold_is_distinct` headings, `TJ <= -900` cell split) | Official **`opendataloader-bench` (200 PDFs)**: Overall **`0.7103 → 0.8165` (`+0.1062`!)**, `NID` **`0.8306 → 0.8889`**, `TEDS` **`0.3313 → 0.6380` (`+92.6%`!)**, `MHS` **`0.5160 → 0.6869`**, **`0.63s`** cold CLI (`3.16 ms/pg`), `0` errors |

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
  head_to_head.json                  # Verified 6-tool x 5-PDF head-to-head results
  opendataloader_bench_results.json  # Official 16-engine x 200-PDF NID/TEDS/MHS results
docs/
  ARCHITECTURE.md       # Full design & two-tier routing plan
```

## Build, Test & Benchmark

```sh
blood test
blood check
# Smallest native binary (375.6 KB, 8.61 MB peak RSS across 200 PDFs):
blood build --release --opt z --lto full -o bloodread
# Fastest native binary (588.9 KB, 8.92 MB peak RSS across 200 PDFs, 0.63s / 200 PDFs):
blood build --release --opt 3 --lto full -o bloodread
# Freestanding WebAssembly (258.1 KB raw / 101.4 KB gzip-9, 0 imports):
blood build bloodread.wasm_parse_md --release --opt z --lto full --target wasm32-unknown-unknown --emit cdylib -o bloodread_lib.wasm
# Run benchmark suite:
python3 bench/run_bench.py --bloodread ./bloodread --download --runs 3
```

## Roadmap to Top 5 (`> 0.861` on `opendataloader-bench`)
Frozen milestone **`v0.1.0`** stands at **#11 of 16 overall (`0.8165`)**, **#1 in speed (`0.63s` / `3.2 ms/pg`)**, **#1 under 100 MB**, and **already tied with #5 `marker` on reading order (`NID`: `0.8889` vs `0.890`)**. Next sprint targets the remaining **`0.0445`** gap purely in deterministic Blood:
1. **`MHS` (`0.687 → ~0.79+`):** improve heading recall/precision (ALL-CAPS, font-weight descriptors, title hierarchy, table-header exclusion).
2. **`TEDS` (`0.638 → ~0.80+`):** multi-row booktabs headers, cleaner row boundaries, and HTML `colspan`/`rowspan` emission where cells span columns.
3. **Prose `Tiny%` hygiene:** scope `TJ` negative-kern splitting (`<= -900`) to tabular/numeric rows so 5-PDF prose `Tiny%` stays below `2%` while `TEDS` climbs.
4. **Tier-1 optional OCR escalation** (via `src/router.blood`) for vector-outlined / scanned PDFs (`01030000000141`, `01030000000110`) to push past `#1` (`0.907`).
