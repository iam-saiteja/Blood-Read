# bloodread — Architecture & Milestone Plan

> **Codename:** `BloodNeuron`  
> **Tagline:** *A tiny, zero-dependency, universal document-to-Markdown & JSON-AST engine.*  
> **Goal:** A single tiny, zero-Python, zero-PyTorch document-to-Markdown & JSON-AST engine written in **Blood**, with **two-tier per-page routing**, **native MCP**, **C-ABI**, and **WebAssembly** output.

---

## 1. Cross-Platform Output Guarantee

Even though development happens in WSL2 (`Ubuntu-24.04`, Blood's tier-1 platform), `bloodread`'s outputs are completely cross-platform:

| Output Target | Runs On | Use Case |
|---|---|---|
| **Native CLI binary** | Linux x64/ARM64, macOS, Windows (via CI / native build) | Local CLI, CI pipelines, Docker (<15 MB) |
| **WebAssembly (`.wasm`)** | Browsers, Node/Bun/Deno, Cloudflare Workers (any OS) | Client-side private parsing — files never leave device |
| **MCP / HTTP Server** | Any OS / editor (Antigravity, Claude Code, Cursor, VS Code) | Drop-in agent tool (`read_doc`, `read_page`, `extract_tables`) |
| **C-ABI Library** | Python, TypeScript, Rust, Go, C# | Fast embedded document parsing |
| **Output Formats** | Markdown + JSON AST (page, bbox, kind, confidence) | Grounded RAG, citations, token-budgeted chunking |

---

## 2. Core Design: Surgical Two-Tier Parsing

Most existing parsers either **destroy layout/tables** or **run a gigabyte-scale ML model on every page**. `bloodread` routes **per page**:

```text
Input (PDF / DOCX / PPTX / XLSX / HTML / EPUB / CSV)
        │
        ▼
┌──────────────────────────────────────────────┐
│ TIER 0 — Pure Blood (0 ML, 0 GPU, ms/page)   │
│  • Container/ZIP + XML readers (Office/EPUB) │
│  • PDF object/xref + FlateDecode streams     │
│  • Glyph (x, y) + font + ToUnicode CMap      │
│  • Multi-column reading-order solver         │
│  • Ruled + whitespace table reconstructor    │
│  • Header/footer/page-number deduplicator    │
└──────────────────┬───────────────────────────┘
                   │
                   ▼
          Per-Page Confidence Score
   ├── HIGH (target 80–90% digital pages) ──► Emit Markdown + JSON AST
   └── LOW  (scanned / garbled / dense math)
                   │
                   ▼
┌──────────────────────────────────────────────┐
│ TIER 1 — Surgical Escalation (per page only) │
│  • Pluggable via Blood effect system         │
│  • Option A: Local OCR / ONNX model          │
│  • Option B: External / local VLM endpoint   │
│  • Option C: Pure offline (flag page loudly) │
│  • Merged back preserving page + bbox AST    │
└──────────────────────────────────────────────┘
```

---

## 3. Canonical Document AST (Single Source of Truth)

Every format parser produces the **same** internal IR before rendering Markdown or JSON:

- `Document`: `{ source, format, page_count, pages[], metadata }`
- `Page`: `{ index, width, height, confidence, tier_used, flags[], blocks[] }`
- `Block`: `{ kind, bbox, level?, text?, rows?, cells?, citation_id }`
  - `kind`: `heading | paragraph | list_item | table | code | quote | image_ref | footnote | raw_fallback`
- `Flags`: `scanned | garbled_cmap | overlapping_columns | complex_table | math_detected | truncated`

**Why this matters:** Renderers (Markdown, JSON AST, chunked RAG JSONL, HTML preview) stay tiny and consistent across every input format.

---

## 4. Module Layout

```text
bloodread/
├── src/
│   ├── main.blood            # CLI entrypoint (convert, inspect, bench, mcp)
│   ├── ast.blood             # Canonical Document/Page/Block IR
│   ├── render.blood          # Single-pass Markdown & JSON AST renderers
│   ├── wasm.blood            # Freestanding C-ABI / Wasm exports (0 imports)
│   ├── core/
│   │   ├── zip.blood         # Bounds-checked ZIP reader + reusable InflateScratch
│   │   └── xml.blood         # Zero-copy streaming XML/HTML scanner
│   ├── formats/
│   │   ├── html.blood        # Single-pass HTML -> AST
│   │   ├── csv.blood         # RFC 4180 CSV/TSV -> table AST
│   │   ├── office.blood      # DOCX / PPTX / XLSX -> AST
│   │   └── epub.blood        # EPUB -> AST
│   ├── pdf/                  # Tier-0 PDF geometry engine (obj, cmap, content, layout, mod)
│   ├── router.blood          # Per-page confidence scoring + Tier-1 escalation
│   └── mcp.blood             # Stdio MCP server (read_doc, inspect_doc, read_page)
├── tests/                    # Deterministic unit & roundtrip test suite (22 tests)
├── bench/                    # 5-PDF & 200-PDF opendataloader-bench harnesses + JSON reports
├── web/index.html            # Zero-upload browser demo wired to bloodread_lib.wasm
└── docs/ARCHITECTURE.md
```

*(Exact Blood module/package filenames will match the installed `blood new` template once initialized.)*

---

## 5. Milestones & Public Scoreboard

### Milestone 1 — MVP (Fastest Useful Win)
- `bloodread` CLI + canonical AST + Markdown/JSON renderers
- Formats: **HTML**, **CSV**, **DOCX**, **PPTX**, **XLSX** (pure Blood ZIP + XML)
- Golden fixture tests (`blood test`)
- Basic stdio **MCP server** (`read_doc`, `inspect_doc`)

### Milestone 2 — The Killer Core (Tier-0 PDF Geometry Engine)
- PDF trailer/xref/object parser + `FlateDecode` decompression
- Content stream parser, text state matrix, `ToUnicode` CMap decoding
- `(x, y)` bounding-box reconstruction → line/paragraph grouping
- Multi-column reading-order solver + font-size heading detection
- Ruled (vector line) & borderless (alignment/whitespace) table builder
- Repeating header/footer/page-number removal

### Milestone 3 — Confidence Router & Tier-1 Escalation
- Per-page confidence scorer (`scanned`, `garbled_cmap`, `complex_table`, `math`)
- Blood **effect-typed** escalator interface:
  - `MockEscalator` (deterministic tests!)
  - Local OCR / ONNX adapter
- Pluggable OpenAI-compatible VLM endpoint (local or hosted)

### Milestone 4 — Wasm + Public Benchmarks
- Wasm build target (browser demo + Cloudflare Worker example)
- Head-to-head benchmark scripts comparing **bloodread** against both lightweight single-binary extractors and heavy ML parsers:
  - **Accuracy:** `DP-Bench` (**NID** reading order, **TEDS** table accuracy, **MHS** headings) + `OmniDocBench` subset + `opendataloader-bench` (200 PDFs)
  - **Systems:** install/binary size (MB), Wasm gzip (KB), cold start (ms), peak RAM (MB), pages/sec on CPU, `% pages escalated to Tier 1`

---

## 6. Design Principles

1. **Zero external runtime deps for Tier 0.** No Python, no Node, no Poppler, no LibreOffice, no Chromium.
2. **Never silently hallucinate garbage.** Low-confidence pages are explicitly flagged (or escalated), never buried as broken text.
3. **Golden-tested from day one.** Every parser bug fix gets a minimal fixture in `fixtures/`.
4. **Effect-isolated I/O.** File reading, HTTP/VLM calls, and clocks live behind explicit effects so the core parser stays pure and trivially Wasm-compatible.
