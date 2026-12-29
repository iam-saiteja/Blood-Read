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
| **bloodread** *(this repo)* | **Blood** | **341 KB stripped (M1 complete + M2 core)** | **Unified: PDF, DOCX, XLSX, PPTX, EPUB, HTML, CSV, TSV + MCP** | **Two-tier: pure `O(n)`/`O(n log n)` Tier 0 + surgical per-page Tier 1 (M3)** |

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
| **M1 — Foundation, Office & MCP** | **Done** (**341 KB**) | AST, Markdown/JSON renderers, ZIP, XML, CSV/TSV, HTML, DOCX (`gridSpan`), XLSX (sheet names, booleans), PPTX (speaker notes), EPUB (OPF spine), CLI, stdio MCP server (`read_doc`, `inspect_doc`, `read_page`), 17/17 tests passing. |
| **M2 — Tier-0 PDF Engine** | Core done (**297 KB**) | Done: classic xref + PDF 1.5+ XRef streams + ObjStm + fallback scanner, `FlateDecode` + PNG predictor + `ASCIIHexDecode`, `ToUnicode` CMap + WinAnsi, content stream matrix + `TJ` kerning + vector rules, line merge, repeating header/footer strip, ruled table grid, recursive XY-cut multi-column solver, headings/bullets/hyphen de-wrap, per-page confidence flags (`scanned`, `empty`, `garbled_cmap`, `complex_table`). Remaining for M2 hardening: **Form XObject `Do` recursion**, **borderless whitespace tables**, **multiple ruled tables per page**, **real-world PDF corpus testing**. |
| **M3 — Tier-1 Escalation & MCP** | Pending | Effect-typed per-page escalation (local OCR / VLM endpoint) + stdio MCP server. |
| **M4 — Wasm & Public Benchmarks** | Pending | `.wasm` bundle + `DP-Bench` (`NID`, `TEDS`, `MHS`), `OmniDocBench`, `opendataloader-bench` vs competitors. |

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
