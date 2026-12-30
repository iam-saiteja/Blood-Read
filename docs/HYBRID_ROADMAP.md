# `bloodread-hybrid` — Segment 1 Companion Roadmap

> **Status:** Planned (separate companion track — **`bloodread` core stays 100% pure, deterministic, zero-ML, and sub-megabyte**).

## Why a Separate Track?

Document parsing splits cleanly into two categories:

| Track | Category | Footprint | Target Workloads |
|---|---|---|---|
| **`bloodread`** *(core, shipped `v0.4.0`)* | Segment 2 — Deterministic, Zero-ML | `429–684 KB` native / `116.5 KB` gz Wasm, `0` deps | Born-digital PDFs, DOCX, XLSX, PPTX, EPUB, HTML, CSV, TSV; edge, Wasm, embedded, high-throughput RAG |
| **`bloodread-hybrid`** *(this roadmap)* | Segment 1 — Hybrid ML / OCR | `~40–100 MB` optional models | Scanned PDFs, vector-outlined glyphs, garbled CMaps, complex borderless tables, handwriting, charts |

Running heavy ML models on every page wastes 10×–100× compute on the ~85–90% of born-digital pages that Tier 0 already parses in ~3 ms/page. A selective hybrid design keeps **`bloodread`'s speed and memory advantage** while closing the remaining Segment 1 accuracy gap.

---

## Architecture

```mermaid
flowchart LR
    In["Input PDF / Document"] --> T0["Tier 0: bloodread v0.4.0\n(~3 ms/page, 100% JSON bbox,\nconfidence + flags)"]
    T0 --> Gate{"Page flagged?\nscanned | empty |\ngarbled_cmap | complex_table"}
    Gate -- "No (~85–90% pages)" --> Merge["Deterministic AST Merger"]
    Gate -- "Yes (~10–15% pages)" --> T1["Tier 1 Companion\n(optional local ONNX models\nor pluggable VLM API)"]
    T1 --> Merge
    Merge --> Out["Markdown / HTML spans /\nJSON AST with bbox"]
```

## Planned Milestones

### H1 — Pluggable Local OCR (Flagged Pages Only)
- Hook `examples/tier1_escalate.py` (or a thin companion package `bloodread-hybrid`) to a compact mobile OCR model (e.g., `PP-OCRv5 mobile` ONNX, ~15 MB).
- Trigger strictly on `scanned`, `empty`, or `garbled_cmap` flags emitted by `bloodread --json`.
- Target: recover vector-outlined & scanned docs (`01030000000141`, `01030000000110`, and the ~16.2% scanned slice of `ParseBench v1`).

### H2 — Selective Table Structure Model (Cropped Table Bboxes Only)
- Use `bloodread v0.4.0`'s per-block JSON `bbox` coordinates to crop *only* pages/regions flagged `complex_table` (or high rule density with empty extraction).
- Run a compact table-structure ONNX model (e.g., `SLANet` / `TableFormer-small`, ~15–40 MB) and emit semantic HTML `<table>` (`colspan`/`rowspan`) back into the AST.
- Target: push `opendataloader-bench` `TEDS` from `0.7429` toward **`0.88–0.92+`**.

### H3 — Optional VLM Hook (Charts, Handwriting, Schema Extraction)
- Keep frontier VLMs (`ExtractBench` schemas, chart-to-data synthesis, handwriting) strictly opt-in via OpenAI-compatible endpoints so local installs stay ~40–100 MB with zero API lock-in.

### H4 — Benchmarking & Publication
- Evaluate `bloodread-hybrid` honestly against Segment 1 systems (`opendataloader-hybrid`, `Docling`, `Marker`, `MinerU`, `LlamaParse`, `Reducto`, `Surya OCR 2`, `PaddleOCR-VL`) on:
  - `opendataloader-bench` (200 PDFs) — target **`0.90–0.92+`** in **`~3–10s`** total (vs `92.55s–10,786s`!)
  - `ParseBench v1` / `v2` (including scanned pages)
  - `RD-TableBench` (1,000 scanned/complex table images)
  - `ExtractBench` (Tier-0 + Tier-1 → LLM cost-per-page vs Value F1)

## Non-Goals (Guardrails)
- Never bundle ML weights or runtime dependencies into the core `bloodread` binary or `bloodread_lib.wasm`.
- Never merge Segment 1 latency/footprint numbers into Segment 2 tables — report both tracks cleanly and separately.
