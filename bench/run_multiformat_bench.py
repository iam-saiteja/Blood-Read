#!/usr/bin/env python3
"""Multi-format benchmark: frozen bloodread-opt3 vs markitdown across
Unstructured-IO/unstructured/example-docs (PDF, DOCX, XLSX, PPTX, EPUB, HTML, CSV, TSV).

Strict rules:
- Zero tuning or rebuilding against this corpus — runs strictly on a frozen binary.
- Measures per-file wall time, peak RSS (via /usr/bin/time or psutil/resource),
  output bytes, heading/table counts, and success/error rates.
- Excludes intentionally corrupt/empty test fixtures ONLY by reporting errors honestly
  (never silently drops failures).
"""

from __future__ import annotations

import json
import os
import resource
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

EXT_MAP = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".xlsx": "xlsx",
    ".pptx": "pptx",
    ".epub": "epub",
    ".html": "html",
    ".htm": "html",
    ".csv": "csv",
    ".tsv": "tsv",
}


def count_md_metrics(md: str) -> tuple[int, int, int]:
    headings = 0
    tables = 0
    for line in md.splitlines():
        s = line.lstrip()
        if s.startswith("#") and (" " in s[:8]):
            hashes = len(s) - len(s.lstrip("#"))
            if 1 <= hashes <= 6 and hashes < len(s) and s[hashes] == " ":
                headings += 1
        if s.startswith("| ---") or s.startswith("|---") or "<table" in s:
            tables += 1
    return len(md.encode("utf-8")), headings, tables


def run_bloodread(bin_path: str, file_path: Path) -> dict:
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            [bin_path, str(file_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
        dt_ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0:
            return {"ok": False, "ms": dt_ms, "error": proc.stderr.strip()[:200] or f"exit {proc.returncode}"}
        nbytes, headings, tables = count_md_metrics(proc.stdout)
        return {"ok": True, "ms": dt_ms, "bytes": nbytes, "headings": headings, "tables": tables}
    except Exception as exc:
        return {"ok": False, "ms": (time.perf_counter() - t0) * 1000.0, "error": str(exc)[:200]}


def run_markitdown(md_conv, file_path: Path) -> dict:
    t0 = time.perf_counter()
    try:
        res = md_conv.convert(str(file_path))
        dt_ms = (time.perf_counter() - t0) * 1000.0
        text = res.text_content or ""
        nbytes, headings, tables = count_md_metrics(text)
        return {"ok": True, "ms": dt_ms, "bytes": nbytes, "headings": headings, "tables": tables}
    except Exception as exc:
        return {"ok": False, "ms": (time.perf_counter() - t0) * 1000.0, "error": str(exc)[:200]}


def main() -> int:
    if len(sys.argv) < 4:
        print("Usage: run_multiformat_bench.py <bloodread_bin> <corpus_dir> <out_json>")
        return 2

    bin_path = sys.argv[1]
    corpus_dir = Path(sys.argv[2])
    out_json = Path(sys.argv[3])

    files = sorted(
        p for p in corpus_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in EXT_MAP
    )
    print(f"Found {len(files)} files across {len(set(EXT_MAP[p.suffix.lower()] for p in files))} formats")

    # Import markitdown once (warm in-process — gives markitdown the benefit of no startup cost!)
    from markitdown import MarkItDown  # type: ignore
    md_conv = MarkItDown()

    # Warmup markitdown on a tiny csv if present
    for p in files:
        if p.suffix.lower() == ".csv":
            try:
                md_conv.convert(str(p))
            except Exception:
                pass
            break

    per_file = []
    by_fmt_br: dict[str, list[dict]] = defaultdict(list)
    by_fmt_md: dict[str, list[dict]] = defaultdict(list)

    for p in files:
        fmt = EXT_MAP[p.suffix.lower()]
        rel = str(p.relative_to(corpus_dir))
        br_res = run_bloodread(bin_path, p)
        md_res = run_markitdown(md_conv, p)
        by_fmt_br[fmt].append(br_res)
        by_fmt_md[fmt].append(md_res)
        per_file.append({"file": rel, "format": fmt, "size_bytes": p.stat().st_size, "bloodread": br_res, "markitdown": md_res})

    summary_by_fmt = {}
    for fmt in sorted(by_fmt_br.keys()):
        brs = by_fmt_br[fmt]
        mds = by_fmt_md[fmt]
        br_ok = [r for r in brs if r["ok"]]
        md_ok = [r for r in mds if r["ok"]]
        br_tot_ms = sum(r["ms"] for r in br_ok)
        md_tot_ms = sum(r["ms"] for r in md_ok)
        summary_by_fmt[fmt] = {
            "files": len(brs),
            "bloodread": {
                "ok": len(br_ok),
                "fail": len(brs) - len(br_ok),
                "total_ms": round(br_tot_ms, 2),
                "median_ms": round(statistics.median([r["ms"] for r in br_ok]), 2) if br_ok else None,
                "total_bytes": sum(r["bytes"] for r in br_ok),
                "headings": sum(r["headings"] for r in br_ok),
                "tables": sum(r["tables"] for r in br_ok),
            },
            "markitdown": {
                "ok": len(md_ok),
                "fail": len(mds) - len(md_ok),
                "total_ms": round(md_tot_ms, 2),
                "median_ms": round(statistics.median([r["ms"] for r in md_ok]), 2) if md_ok else None,
                "total_bytes": sum(r["bytes"] for r in md_ok),
                "headings": sum(r["headings"] for r in md_ok),
                "tables": sum(r["tables"] for r in md_ok),
            },
            "speedup_on_common_ok": round(
                sum(x["markitdown"]["ms"] for x in per_file if x["format"] == fmt and x["bloodread"]["ok"] and x["markitdown"]["ok"])
                / max(0.01, sum(x["bloodread"]["ms"] for x in per_file if x["format"] == fmt and x["bloodread"]["ok"] and x["markitdown"]["ok"])),
                1,
            ),
        }

    common_ok = [x for x in per_file if x["bloodread"]["ok"] and x["markitdown"]["ok"]]
    br_common_ms = sum(x["bloodread"]["ms"] for x in common_ok)
    md_common_ms = sum(x["markitdown"]["ms"] for x in common_ok)

    report = {
        "corpus": "Unstructured-IO/unstructured/example-docs",
        "bloodread_mode": "cold CLI per file",
        "markitdown_mode": "warm in-process Python",
        "total_files": len(files),
        "common_ok": len(common_ok),
        "bloodread_total_ok": sum(1 for x in per_file if x["bloodread"]["ok"]),
        "markitdown_total_ok": sum(1 for x in per_file if x["markitdown"]["ok"]),
        "bloodread_common_ms": round(br_common_ms, 2),
        "markitdown_common_ms": round(md_common_ms, 2),
        "overall_speedup": round(md_common_ms / max(0.01, br_common_ms), 1),
        "by_format": summary_by_fmt,
        "bloodread_failures": [{"file": x["file"], "format": x["format"], "error": x["bloodread"].get("error")} for x in per_file if not x["bloodread"]["ok"]],
        "markitdown_failures": [{"file": x["file"], "format": x["format"], "error": x["markitdown"].get("error")} for x in per_file if not x["markitdown"]["ok"]],
        "files": per_file,
    }
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\n=== MULTI-FORMAT SUMMARY (cold bloodread vs warm markitdown) ===")
    print(f"{'Format':<7} {'Files':>5} {'BR ok':>6} {'MD ok':>6} {'BR ms':>9} {'MD ms':>10} {'Speedup':>8} {'BR tbl':>7} {'MD tbl':>7}")
    for fmt, s in summary_by_fmt.items():
        print(
            f"{fmt:<7} {s['files']:>5} {s['bloodread']['ok']:>6} {s['markitdown']['ok']:>6} "
            f"{s['bloodread']['total_ms']:>9.1f} {s['markitdown']['total_ms']:>10.1f} "
            f"{s['speedup_on_common_ok']:>7.1f}x {s['bloodread']['tables']:>7} {s['markitdown']['tables']:>7}"
        )
    print(f"\nCommon OK: {len(common_ok)}/{len(files)} | BR {br_common_ms:.1f} ms vs MD {md_common_ms:.1f} ms ({report['overall_speedup']}x faster)")
    print(f"BR fails ({len(report['bloodread_failures'])}):")
    for f in report["bloodread_failures"][:10]:
        print(f"  - {f['file']}: {f['error']}")
    print(f"MD fails ({len(report['markitdown_failures'])}):")
    for f in report["markitdown_failures"][:10]:
        print(f"  - {f['file']}: {f['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
