# bloodread

A minimal, zero-dependency, universal **document → Markdown & JSON AST** engine written in **Blood**.

- **Zero external runtime deps:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Built-in deflate/zlib:** uses `std.compress.deflate` with reusable scratch buffers (`InflateScratch`).
- **Predictable complexity:** single-pass `O(n)` streaming scanners, `O(n log n)` layout/table solving, zero-copy byte-slice tokens, flat contiguous AST, bounded extraction caps.
- **Multi-surface target:** native CLI binaries, WebAssembly (`.wasm`), C-ABI library, and stdio MCP server.

## Competitive Landscape (Reference Baseline)

> *`bloodread` scores stay explicitly `TBD` until measured head-to-head on `DP-Bench`, `OmniDocBench`, and `opendataloader-bench` (Milestone 4). Reported competitor numbers come from their public docs/benchmarks.*

| Tool | Runtime | Install / Binary Size | Scope | Table / Layout Strategy |
|---|---|---|---|---|
| **Docling** (IBM) | Python + PyTorch | ~1–1.8 GB+ (+ ~500 MB weights) | PDF, DOCX, PPTX, XLSX, HTML, Images | ML layout + TableFormer + OCR |
| **Marker** (Datalab) | Python + PyTorch | ~1 GB+ | PDF (primary) | Surya vision/OCR models (GPU-oriented) |
| **MarkItDown** (Microsoft) | Python | ~180–250 MB | Broad Office/PDF/web/audio | Lightweight text extraction |
| **kreuzberg** | Rust core | ~71 MB | Multi-format extraction | Native parsers + optional OCR |
| **pdf-inspector + anydoc** (Firecrawl) | Rust | Native, no ML weights | Split (PDF + Office) | Fast Tier-0 classify + selective OCR |
| **pdf_oxide** | Rust | Native, no C/C++ deps | PDF-focused | Pure native PDF engine |
| **weavon extract** | Rust | Single self-contained binary | PDF/DOCX/PPTX/EPUB/HTML | Multi-column layout sorting |
| **undoc** | Rust | Native CLI/lib | Office only (DOCX/XLSX/PPTX) | Pure OOXML parsers |
| **bloodread** *(this repo)* | **Blood** | **526 KB stripped (M1 + M2 + M3)** | **Unified: PDF, DOCX, XLSX, PPTX, EPUB, HTML, CSV, TSV + MCP + Tier-1 Router** | **Two-tier: pure `O(n)`/`O(n log n)` Tier 0 + effect-typed Tier-1 escalation** |

## Project Layout

```text
package.blood
src/
  main.blood            # CLI entrypoint + format dispatch
  ast.blood             # Canonical Document / Page / Block IR
  render.blood          # Single-pass Markdown & JSON AST renderers
  core/
    xml.blood           # Zero-copy O(n) streaming XML/HTML scanner
    zip.blood           # Bounds-checked ZIP reader + reusable InflateScratch
  formats/
    csv.blood           # RFC 4180 CSV/TSV parser
    html.blood          # Single-pass HTML parser
    office.blood        # DOCX (gridSpan) / XLSX (named sheets, bools) / PPTX (notes)
    epub.blood          # EPUB (container.xml -> OPF manifest/spine -> HTML)
  router.blood          # Effect-typed Tier-1 surgical per-page Escalator router
  mcp.blood             # Stdio MCP JSON-RPC 2.0 server (read_doc, inspect_doc, read_page)
  pdf/
    obj.blood           # Xref (classic + XRef stream), ObjStm, FlateDecode + PNG predictor
    cmap.blood          # ToUnicode CMap (1/2-byte CID, UTF-16BE), Differences, WinAnsi
    content.blood       # Content stream matrix, Tj/TJ kerning, vector rules, image ops
    layout.blood        # Line merge, header/footer strip, ruled tables, XY-cut, confidence
    mod.blood           # Catalog/page tree walker, resource loader, parse_pdf()
tests/
  bloodread_tests.blood # CSV/HTML/DOCX/XLSX/PPTX/ZIP unit & roundtrip tests
  pdf_tests.blood       # PDF FlateDecode, XY-cut, ruled table, CMap, HF strip, scan detect
docs/
  ARCHITECTURE.md       # Full design, two-tier routing & benchmark plan
```

## Milestone Status

| Milestone | Status | Details |
|---|---|---|
| **M1 — Foundation, Office & MCP** | **Done** (**341 KB**) | AST, Markdown/JSON renderers, ZIP, XML, CSV/TSV, HTML, DOCX (`gridSpan`), XLSX (sheet names, booleans), PPTX (speaker notes), EPUB (OPF spine), CLI, stdio MCP server (`read_doc`, `inspect_doc`, `read_page`). |
| **M2 — Tier-0 PDF Engine** | **Done** (**357 KB**) | Classic `xref` + PDF 1.5+ XRef streams + ObjStm + corrupt-xref scan repair, `FlateDecode` (single-EOL safe for Adler-32 bytes ending in `0x0A`/`0x0D`) + PNG predictor, `ToUnicode` CMap + WinAnsi, Form XObject `Do` recursion, rotated watermark filter, baseline snapping, repeating header/footer strip, multi-table solver (grid + `booktabs` H-rule), XY-cut multi-column reading order, LaTeX bold font detection, per-page confidence flags. 19/19 tests passing. |
| **M3 — Tier-1 Escalation & Table Upgrade** | **Done** (**526 KB**) | Effect-typed `Escalator` service (`OfflineEscalator`, `CommandEscalator` via `--escalate-cmd` / `--escalate-threshold`, `MockEscalator`), plus 1pt-binned column-occupancy histogram splitter for `booktabs` H-rule-only tables. 22/22 tests passing. |
| **M4 — Wasm & Public Benchmarks** | Next | `.wasm` bundle + head-to-head `DP-Bench` (`NID`, `TEDS`, `MHS`), `OmniDocBench`, and `opendataloader-bench` vs competitors. |

## Early Real-World PDF Measurements (M3, single machine, cold CLI)

> *These are real external PDFs (not synthetic unit tests). Full public benchmark scores (`DP-Bench`, `OmniDocBench`, `opendataloader-bench`) arrive in Milestone 4.*

| Document | Pages | Wall Time | Peak RSS | Result |
|---|---|---|---|---|
| W3C `dummy.pdf` (13 KB) | 1 | `0.00s` | `2.16 MB` | Exact match: `Dummy PDF file` |
| arXiv `1706.03762` *Attention Is All You Need* (2.2 MB) | 15 | `0.04s` (`2.6 ms/page`) | `5.2 MB` | All 11 top-level headings extracted, rotated `arXiv` watermark removed, Unicode (`Łukasz`, `∗`, `†`, `‡`) decoded, **3 real `booktabs` tables extracted** (Table 1 & Table 4 cell-by-cell; Table 3 numeric columns partially grouped — next accuracy push for M4). |

## Complexity Summary

| Stage | Time | Space |
|---|---|---|
| ZIP EOCD scan | `O(min(n, 65557))` | `O(1)` |
| ZIP central directory index | `O(entries)` | `O(entries)` |
| ZIP / PDF deflate | `O(stream_bytes)` | reusable `InflateScratch`, hard-capped at 64 MiB |
| XML/HTML pull scanner | `O(n)` | `O(1)` cursor, zero allocations per token |
| CSV/TSV parser | `O(n)` | output AST + one reused `Bytes` buffer |
| Markdown / JSON render | `O(output_bytes)` | single growable `Bytes` buffer |

## Usage

```sh
bloodread report.docx
bloodread sheet.xlsx --json
bloodread deck.pptx --out deck.md
```

## Build & Test

```sh
blood test
blood check
blood lint
blood build --release --opt z --lto full -o bloodread
```
