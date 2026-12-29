# bloodread

A tiny, zero-dependency, universal **document → Markdown & JSON AST** engine written in **Blood**.

- **Zero external runtime deps:** no Python, no Node, no PyTorch, no Poppler, no LibreOffice.
- **Built-in deflate:** uses `std.compress.deflate` with reusable scratch buffers (`InflateScratch`).
- **Predictable complexity:** single-pass `O(n)` streaming XML/HTML/CSV scanners, zero-copy byte-slice tokens, flat contiguous AST, bounded extraction caps.
- **Multi-surface target:** native CLI binaries, WebAssembly (`.wasm`), C-ABI library, and MCP server.

## Supported Formats (Milestone 1)

| Format | Status | Notes |
|---|---|---|
| `CSV` / `TSV` | Done | RFC 4180 single-pass `O(n)` |
| `HTML` | Done | Streaming, strips `script`/`style`/`head`/`svg`, preserves headings, lists, quotes, code, tables, entities |
| `DOCX` | Done | Pure-Blood ZIP + OOXML (`headings`, `lists`, `paragraphs`, `tables`) |
| `XLSX` | Done | Pure-Blood ZIP + OOXML (shared strings, inline strings, sparse columns, multi-sheet) |
| `PPTX` | Done | Pure-Blood ZIP + OOXML (numeric slide sort, titles, bodies, tables) |
| `PDF` | Milestone 2 | Tier-0 geometry engine (`FlateDecode`, `ToUnicode`, XY-cut reading order, table solver) |
| `Tier-1 Escalation` | Milestone 3 | Confidence-gated per-page escalation to OCR / VLM behind explicit effects |
| `Wasm` + Benchmarks | Milestone 4 | `.wasm` demo + `DP-Bench` / `OmniDocBench` / `opendataloader-bench` scoreboard |

## Complexity Summary

| Stage | Time | Space |
|---|---|---|
| ZIP EOCD scan | `O(min(n, 65557))` | `O(1)` |
| ZIP central directory index | `O(entries)` | `O(entries)` |
| ZIP deflate extraction | `O(entry_bytes)` | reusable `InflateScratch`, hard-capped at 64 MiB |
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
