#!/usr/bin/env python3
"""Exact pdf_oxide-style head-to-head benchmark:
  frozen bloodread v0.3.0 (cold CLI — includes OS spawn, file open, full layout,
  table solver, colspan/rowspan HTML, Markdown render)
vs
  pdf_oxide 0.3.82 (warm in-process to_markdown — NO startup overhead!)
  pymupdf (warm in-process get_text)
  pypdfium2 (warm in-process get_text)
  pypdf (warm in-process extract_text)

Follows pdf_oxide's own benchmarks/speed_claims.json methodology:
  - Alternating execution order per document
  - Best of 3 per document (for 200 ODL + 9 holdout PDFs); single pass on 1,010 ParseBench PDFs
  - Reports mean, p50 (median), p95, p99, max, pass rate, paired ratio (competitor / bloodread),
    and paired win counts.
"""

from __future__ import annotations

import json
import math
import statistics
import subprocess
import sys
import time
from pathlib import Path

import pdf_oxide
import pymupdf
import pypdf
import pypdfium2 as pdfium

BIN3 = "/home/sai/.cache/v030_build/bloodread-opt3"
BINZ = "/home/sai/.cache/v030_build/bloodread-optz"
OUT_JSON = Path("/mnt/c/Users/iamsa/Documents/Projects/BloodNeuron/bench/pdf_oxide_style_results.json")


def pct(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    k = (len(s) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] + (s[c] - s[f]) * (k - f)


def summarize(vals: list[float], total_docs: int, pass_cnt: int) -> dict:
    return {
        "n": len(vals),
        "pass_rate_pct": round(100.0 * pass_cnt / max(1, total_docs), 2),
        "total_s": round(sum(vals) / 1000.0, 3),
        "mean_ms": round(statistics.mean(vals), 3) if vals else None,
        "p50_ms": round(pct(vals, 0.50), 3) if vals else None,
        "p95_ms": round(pct(vals, 0.95), 3) if vals else None,
        "p99_ms": round(pct(vals, 0.99), 3) if vals else None,
        "max_ms": round(max(vals), 3) if vals else None,
    }


def run_bloodread(bin_path: str, pdf_path: Path) -> tuple[bool, float, int]:
    t0 = time.perf_counter()
    try:
        r = subprocess.run([bin_path, str(pdf_path)], capture_output=True, timeout=30, check=False)
        ms = (time.perf_counter() - t0) * 1000.0
        return (r.returncode == 0), ms, len(r.stdout)
    except Exception:
        return False, (time.perf_counter() - t0) * 1000.0, 0


def run_oxide_md(pdf_path: Path) -> tuple[bool, float, int]:
    t0 = time.perf_counter()
    try:
        doc = pdf_oxide.PdfDocument(str(pdf_path))
        out = "\n".join(doc.to_markdown(i) for i in range(doc.page_count))
        ms = (time.perf_counter() - t0) * 1000.0
        return True, ms, len(out.encode("utf-8"))
    except Exception:
        return False, (time.perf_counter() - t0) * 1000.0, 0


def run_oxide_text(pdf_path: Path) -> tuple[bool, float, int]:
    t0 = time.perf_counter()
    try:
        doc = pdf_oxide.PdfDocument(str(pdf_path))
        out = "\n".join(doc.extract_text(i) for i in range(doc.page_count))
        ms = (time.perf_counter() - t0) * 1000.0
        return True, ms, len(out.encode("utf-8"))
    except Exception:
        return False, (time.perf_counter() - t0) * 1000.0, 0


def run_pymupdf_text(pdf_path: Path) -> tuple[bool, float, int]:
    t0 = time.perf_counter()
    try:
        doc = pymupdf.open(str(pdf_path))
        out = "\n".join(pg.get_text("text") for pg in doc)
        doc.close()
        ms = (time.perf_counter() - t0) * 1000.0
        return True, ms, len(out.encode("utf-8"))
    except Exception:
        return False, (time.perf_counter() - t0) * 1000.0, 0


def run_pdfium_text(pdf_path: Path) -> tuple[bool, float, int]:
    t0 = time.perf_counter()
    try:
        doc = pdfium.PdfDocument(str(pdf_path))
        parts = []
        for i in range(len(doc)):
            tp = doc[i].get_textpage()
            parts.append(tp.get_text_range())
        doc.close()
        out = "\n".join(parts)
        ms = (time.perf_counter() - t0) * 1000.0
        return True, ms, len(out.encode("utf-8"))
    except Exception:
        return False, (time.perf_counter() - t0) * 1000.0, 0


def run_pypdf_text(pdf_path: Path) -> tuple[bool, float, int]:
    t0 = time.perf_counter()
    try:
        reader = pypdf.PdfReader(str(pdf_path))
        out = "\n".join((pg.extract_text() or "") for pg in reader.pages)
        ms = (time.perf_counter() - t0) * 1000.0
        return True, ms, len(out.encode("utf-8"))
    except Exception:
        return False, (time.perf_counter() - t0) * 1000.0, 0


def bench_suite(name: str, pdfs: list[Path], best_of: int, engines: list[tuple[str, object]]) -> dict:
    print(f"\n=== SUITE: {name} ({len(pdfs)} PDFs, best_of={best_of}, alternating order) ===", flush=True)
    # Warm up every engine once on the first doc
    for en, fn in engines:
        try:
            fn(pdfs[0])
        except Exception:
            pass

    times: dict[str, list[float]] = {en: [] for en, _ in engines}
    passes: dict[str, int] = {en: 0 for en, _ in engines}
    per_doc: list[dict] = []

    for i, p in enumerate(pdfs):
        order = engines if (i % 2 == 0) else list(reversed(engines))
        doc_rec = {"file": p.name, "size_bytes": p.stat().st_size}
        for en, fn in order:
            best_ms = None
            ok_any = False
            for _ in range(best_of):
                ok, ms, _ = fn(p)
                if ok:
                    ok_any = True
                    if best_ms is None or ms < best_ms:
                        best_ms = ms
            if ok_any and best_ms is not None:
                passes[en] += 1
                times[en].append(best_ms)
                doc_rec[en] = best_ms
        per_doc.append(doc_rec)

    stats_out = {en: summarize(times[en], len(pdfs), passes[en]) for en, _ in engines}
    print(f"{'Engine':<28} {'Pass%':>6} {'Total s':>8} {'Mean':>8} {'p50':>8} {'p95':>8} {'p99':>8} {'Max':>8}")
    for en, _ in engines:
        s = stats_out[en]
        print(
            f"{en:<28} {s['pass_rate_pct']:>5.1f}% {s['total_s']:>7.3f}s "
            f"{s['mean_ms']:>7.2f} {s['p50_ms']:>7.2f} {s['p95_ms']:>7.2f} {s['p99_ms']:>7.2f} {s['max_ms']:>7.2f}"
        )

    # Paired ratios: competitor / bloodread-opt3 (cold)
    ratios = {}
    br_key = "bloodread_v030_cold_md"
    for en, _ in engines:
        if en == br_key:
            continue
        paired = [d[en] / d[br_key] for d in per_doc if br_key in d and en in d and d[br_key] > 0]
        wins = sum(1 for r in paired if r > 1.0)
        if paired:
            ratios[en] = {
                "paired_docs": len(paired),
                "bloodread_wins": wins,
                "bloodread_win_pct": round(100.0 * wins / len(paired), 1),
                "median_ratio_x": round(statistics.median(paired), 2),
                "mean_ratio_x": round(statistics.mean(paired), 2),
                "total_ratio_x": round(
                    sum(d[en] for d in per_doc if br_key in d and en in d)
                    / max(0.001, sum(d[br_key] for d in per_doc if br_key in d and en in d)),
                    2,
                ),
            }
            r = ratios[en]
            print(
                f"  vs {en:<26}: bloodread wins {r['bloodread_wins']}/{r['paired_docs']} ({r['bloodread_win_pct']}%) "
                f"| median {r['median_ratio_x']}x | mean {r['mean_ratio_x']}x | total {r['total_ratio_x']}x faster"
            )
    return {"docs": len(pdfs), "best_of": best_of, "engines": stats_out, "paired_vs_bloodread_cold": ratios}


def main() -> int:
    odl_pdfs = sorted(Path("/home/sai/.cache/opendataloader-bench/pdfs").glob("*.pdf"))
    hold_pdfs = sorted(Path("/home/sai/.cache/holdout_pdfs").glob("*.pdf"))
    pb_tbl = sorted(Path("/home/sai/.cache/extra_benches/pb_v1_data/docs/table").glob("*.pdf"))
    pb_txt = sorted(Path("/home/sai/.cache/extra_benches/pb_v1_data/docs/text").glob("*.pdf"))
    # Deduplicate ParseBench PDFs
    pb_all = sorted({p.resolve(): p for p in (pb_tbl + pb_txt)}.values(), key=lambda x: str(x))

    engines_full = [
        ("bloodread_v030_cold_md", lambda p: run_bloodread(BIN3, p)),
        ("pdf_oxide_warm_md", run_oxide_md),
        ("pdf_oxide_warm_text", run_oxide_text),
        ("pymupdf_warm_text", run_pymupdf_text),
        ("pypdfium2_warm_text", run_pdfium_text),
        ("pypdf_warm_text", run_pypdf_text),
    ]
    engines_fast_pb = [
        ("bloodread_v030_cold_md", lambda p: run_bloodread(BIN3, p)),
        ("pdf_oxide_warm_md", run_oxide_md),
        ("pdf_oxide_warm_text", run_oxide_text),
        ("pymupdf_warm_text", run_pymupdf_text),
    ]

    results = {
        "methodology": "pdf_oxide benchmarks/speed_claims.json style (alternating order per doc, best-of-3 on ODL & holdout, mean/p50/p95/p99/max/pass_rate/paired ratios). Note: bloodread pays full OS process spawn + open + layout + table + HTML span + Markdown render per doc; all competitors are warm in-process!",
        "versions": {
            "bloodread": "0.3.0 (frozen, opt3, 664.5 KB, 0 deps)",
            "pdf_oxide": getattr(pdf_oxide, "__version__", "0.3.82"),
            "pymupdf": pymupdf.__version__,
            "pypdf": pypdf.__version__,
        },
        "suites": {
            "opendataloader_200": bench_suite("opendataloader-bench (200 real-world PDFs)", odl_pdfs, 3, engines_full),
            "blind_holdout_400p": bench_suite("blind holdout (9 PDFs, 400 pages)", hold_pdfs, 3, engines_full),
            "parsebench_v1_all": bench_suite(f"ParseBench v1 ({len(pb_all)} enterprise PDFs)", pb_all, 1, engines_fast_pb),
        },
    }
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved -> {OUT_JSON}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
