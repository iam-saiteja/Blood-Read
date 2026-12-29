# bloodread

A minimal, zero-dependency, universal **document → Markdown & JSON AST** engine written in **Blood**.

- **Zero external runtime deps:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Tiny footprint:** **`525.3 KB`** stripped native binary (`PDF + DOCX + XLSX + PPTX + EPUB + HTML + CSV + TSV + MCP + Tier-1 Router`) and **`243.1 KB` raw / `95.3 KB` gzip-9** freestanding **WebAssembly (`.wasm`)** with **zero imports**.
- **Built-in deflate/zlib:** uses `std.compress.deflate` with reusable scratch buffers (`InflateScratch`).
- **Predictable complexity:** single-pass `O(n)` streaming scanners, `O(n log n)` layout/table solving, zero-copy byte-slice tokens, flat contiguous AST, bounded extraction caps.

## Competitive Landscape

> *`bloodread` footprint & speed below are measured directly on this machine. Public accuracy scores (`NID`, `TEDS`, `MHS` on `DP-Bench` / `OmniDocBench` / `opendataloader-bench`) will be filled in as ground-truth corpora and competitor binaries are run through `bench/run_bench.py`.*

| Tool | Runtime | Install / Binary Size | Wasm | Scope |
|---|---|---|---|---|
| **Docling** (IBM) | Python + PyTorch | ~1–1.8 GB+ (+ ~500 MB weights) | No | PDF, DOCX, PPTX, XLSX, HTML, Images |
| **Marker** (Datalab) | Python + PyTorch | ~1 GB+ | No | PDF (primary) |
| **MarkItDown** (Microsoft) | Python | ~180–250 MB | No | Broad Office/PDF/web/audio |
| **kreuzberg** | Rust core | ~71 MB | — | Multi-format extraction |
| **pdf-inspector + anydoc** (Firecrawl) | Rust | Native, no ML weights | — | Split (PDF + Office) |
| **pdf_oxide** | Rust | Native, no C/C++ deps | Yes | PDF-focused |
| **weavon extract** | Rust | Single self-contained binary | — | PDF/DOCX/PPTX/EPUB/HTML |
| **undoc** | Rust | Native CLI/lib | — | Office only (DOCX/XLSX/PPTX) |
| **bloodread** *(this repo)* | **Blood** | **`525.3 KB` stripped native** *(~357 KB without `std.sys.Process`)* | **`95.3 KB` gzip-9** *(243.1 KB raw, 0 imports)* | **Unified: PDF, DOCX, XLSX, PPTX, EPUB, HTML, CSV, TSV + MCP + Tier-1 Router** |

## Verified M4 Multi-PDF Baseline (`bench/run_bench.py`)

Measured on **68 real pages** across 5 public PDFs (median of 3 cold CLI runs, Linux x86-64 WSL2, `2026-12-29`, raw data in [bench/results.json](bench/results.json)):

| Doc | Genre | Pages | Median ms | ms/page | Peak RSS | Bytes | Headings | Tables | Tiny% (`≤3` chars) | Expect |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `w3c_dummy` | minimal edge case (Adler-32 `0x0A`) | 1 | `2.9` | `2.95` | `2.21 MB` | 15 | 0 | 0 | `0.0%` | `1/1` |
| `arxiv_attention` | LaTeX ML paper (2.2 MB) | 15 | `19.4` | `1.29` | `5.19 MB` | 39,266 | 14 | 3 | `20.6%` | `5/5` |
| `arxiv_rag` | 2-col NLP paper | 19 | `15.4` | **`0.81`** | `3.81 MB` | 70,026 | 23 | 1 | `24.1%` | `3/3` |
| `arxiv_llama` | 27p table-heavy paper | 27 | `25.9` | **`0.96`** | `4.13 MB` | 89,927 | 23 | **9** | `10.0%` | `3/3` |
| `irs_w9` | government form | 6 | `7.7` | `1.28` | `2.81 MB` | 38,478 | 37 | 3 | `4.9%` | `2/2` |

**Freestanding WebAssembly (`src/wasm.blood`):**
- Build: `blood build bloodread.wasm_parse_md --release --opt z --lto full --target wasm32-unknown-unknown --emit cdylib -o bloodread_lib.wasm`
- Size: **`248,904` bytes (`243.1 KB`) raw** | **`97,593` bytes (`95.3 KB`) gzip-9**
- Imports: **none** (0 OS/host dependencies)
- Exports: `memory`, `blood_alloc`, `blood_free`, `bloodread_parse_md`, `bloodread_parse_json`

## Project Layout

```text
package.blood
src/
  main.blood            # Native CLI entrypoint + format dispatch
  wasm.blood            # Freestanding C-ABI / WebAssembly exports (0 imports)
  ast.blood             # Canonical Document / Page / Block IR
  render.blood          # Single-pass Markdown & JSON AST renderers
  router.blood          # Effect-typed Tier-1 surgical per-page Escalator router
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
  run_bench.py          # Reproducible speed/RAM/quality/competitor harness (+ optional GT scoring)
  results.json          # Latest verified run
docs/
  ARCHITECTURE.md       # Full design, two-tier routing & benchmark plan
```

## Milestone Status

| Milestone | Status | Verified Footprint |
|---|---|---|
| **M1 — Foundation, Office, EPUB & MCP** | **Done** | `341 KB` native |
| **M2 — Tier-0 PDF Engine** | **Done** | `357 KB` native |
| **M3 — Effect-Typed Tier-1 Router & `booktabs` Tables** | **Done** | `525.3 KB` native |
| **M4 — Freestanding Wasm & Benchmark Harness** | **Done** | **`95.3 KB` gzip-9 Wasm** + 68-page real baseline |

## Next Optimization & Accuracy Backlog (Driven by `bench/results.json`)

1. **Reduce `Tiny%` orphan lines** (`20.6%` on `arxiv_attention`, `24.1%` on `arxiv_rag`) by snapping LaTeX math subscripts/superscripts and inline citations `[N]` onto their host line.
2. **Trim native binary size (`525.3 KB` → `~360 KB`)** by isolating `std.sys.Process` (`apply_command_escalation`, ~169 KB transitive runtime cost) from the core binary.
3. **Improve multi-column numeric table splitting & heading precision** (e.g. `Table 2`/`Table 3` in LaTeX papers, numbered subheadings `3.1`, header-banner false positives, and `irs_w9` heading count `37`).
4. **Run head-to-head ground-truth benchmarks** (`--corpus <dp-bench|opendataloader-bench> --gt-dir <gt>`) with installed competitors (`pdftotext`, `markitdown`, `docling`, `marker`, `pdf_oxide`, `pdf-inspector` + `anydoc`, `weavon`).

## Build, Test & Benchmark

```sh
blood test
blood check
blood build --release --opt z --lto full -o bloodread
blood build bloodread.wasm_parse_md --release --opt z --lto full --target wasm32-unknown-unknown --emit cdylib -o bloodread_lib.wasm
python3 bench/run_bench.py --bloodread ./bloodread --download --runs 3
```
