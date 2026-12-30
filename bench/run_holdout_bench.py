#!/usr/bin/env python3
"""Reproducible runner for the 9-PDF (400-page) blind generalization holdout.

Measures cold CLI latency, replacement chars, headings, tables, Tiny% lines,
and normalized text similarity vs PyMuPDF (and optionally pdf_oxide).

Usage:
  python bench/run_holdout_bench.py \
    --bloodread dist/bloodread-opt3 \
    --pdf-dir /path/to/holdout_pdfs \
    --out-json bench/holdout_v040.json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path


def norm(text: str) -> str:
    return " ".join(text.split())


def strip_html_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text)


def main() -> int:
    ap = argparse.ArgumentParser(description="Run blind generalization holdout benchmark on bloodread")
    ap.add_argument("--bloodread", required=True, help="Path to bloodread binary")
    ap.add_argument("--pdf-dir", required=True, help="Directory of unseen holdout PDFs")
    ap.add_argument("--out-json", required=True, help="Output JSON path")
    args = ap.parse_args()

    import pymupdf  # type: ignore
    from rapidfuzz import fuzz  # type: ignore

    pdfs = sorted(Path(args.pdf_dir).glob("*.pdf"))
    total_ms = 0.0
    total_pages = 0
    bad_chars = 0
    raw_sims, stripped_sims = [], []
    per_doc = []

    for p in pdfs:
        t0 = time.perf_counter()
        proc = subprocess.run(
            [args.bloodread, str(p)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        ms = (time.perf_counter() - t0) * 1000.0
        total_ms += ms
        md = proc.stdout
        bad_chars += md.count("\ufffd")
        lines = [ln for ln in md.splitlines() if ln.strip()]
        tiny = sum(1 for ln in lines if len(ln.strip()) <= 3)
        headings = sum(1 for ln in lines if ln.lstrip().startswith("#") and " " in ln.lstrip()[:8])
        tables = sum(1 for ln in lines if ln.lstrip().startswith("| ---") or "<table" in ln)

        doc = pymupdf.open(str(p))
        pages = len(doc)
        total_pages += pages
        pymu_txt = norm("\n".join(pg.get_text("text") for pg in doc))
        doc.close()

        sim_raw = fuzz.ratio(norm(md), pymu_txt) / 100.0
        sim_stripped = fuzz.ratio(norm(strip_html_tags(md)), pymu_txt) / 100.0
        raw_sims.append(sim_raw)
        stripped_sims.append(sim_stripped)
        per_doc.append({
            "doc": p.stem,
            "pages": pages,
            "ms": round(ms, 2),
            "sim_pymupdf_raw": round(sim_raw, 3),
            "sim_pymupdf_html_stripped": round(sim_stripped, 3),
            "headings": headings,
            "tables": tables,
            "tiny_pct": round(100.0 * tiny / max(1, len(lines)), 1),
            "fffd": md.count("\ufffd"),
        })

    summary = {
        "pages": total_pages,
        "docs": len(pdfs),
        "total_ms": round(total_ms, 1),
        "ms_per_page": round(total_ms / max(1, total_pages), 2),
        "mean_sim_pymupdf_raw": round(sum(raw_sims) / max(1, len(raw_sims)), 3),
        "mean_sim_pymupdf_html_stripped": round(sum(stripped_sims) / max(1, len(stripped_sims)), 3),
        "replacement_chars": bad_chars,
        "per_doc": per_doc,
    }
    out = Path(args.out_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
