#!/usr/bin/env python3
"""Reproducible runner for opendataloader-project/opendataloader-bench (200 PDFs).

Converts all 200 PDFs with `bloodread` (cold CLI per document), then invokes the
official unmodified `src/evaluator.py` from `opendataloader-bench` to compute
per-document and aggregate NID (200 docs), TEDS (42 docs), MHS (107 docs), and
overall_mean.

Usage:
  python bench/run_odl_bench.py \
    --bloodread dist/bloodread-opt3 \
    --odl-dir /path/to/opendataloader-bench \
    --out-dir /tmp/odl_runs \
    --engine bloodread-v040
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description="Run official opendataloader-bench evaluator on bloodread")
    ap.add_argument("--bloodread", required=True, help="Path to bloodread binary")
    ap.add_argument("--odl-dir", required=True, help="Path to opendataloader-bench clone")
    ap.add_argument("--out-dir", default="/tmp/odl_runs", help="Prediction root directory")
    ap.add_argument("--engine", default="bloodread", help="Engine subdirectory name")
    ap.add_argument("--styles", action="store_true", help="Pass --styles to bloodread")
    ap.add_argument("--copy-eval-to", help="Optional path to copy resulting evaluation.json")
    args = ap.parse_args()

    odl_dir = Path(args.odl_dir).resolve()
    pdf_dir = odl_dir / "pdfs"
    gt_dir = odl_dir / "ground-truth" / "markdown"
    evaluator = odl_dir / "src" / "evaluator.py"
    if not evaluator.is_file() or not pdf_dir.is_dir() or not gt_dir.is_dir():
        raise SystemExit(f"Invalid --odl-dir: expected pdfs/, ground-truth/markdown/, and src/evaluator.py in {odl_dir}")

    pred_root = Path(args.out_dir).resolve()
    md_dir = pred_root / args.engine / "markdown"
    md_dir.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(pdf_dir.glob("*.pdf"))
    extra = ["--styles"] if args.styles else []
    t0 = time.perf_counter()
    errors = 0
    for p in pdfs:
        proc = subprocess.run(
            [args.bloodread, *extra, str(p)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0:
            errors += 1
            (md_dir / f"{p.stem}.md").write_text("", encoding="utf-8")
        else:
            (md_dir / f"{p.stem}.md").write_text(proc.stdout, encoding="utf-8")
    elapsed = time.perf_counter() - t0
    print(f"Converted {len(pdfs)} PDFs in {elapsed:.3f}s ({elapsed/max(1,len(pdfs))*1000:.2f} ms/PDF), errors={errors}")

    # Run the exact unmodified official evaluator.py
    subprocess.run(
        [
            sys.executable,
            str(evaluator),
            "--ground-truth-dir", str(gt_dir),
            "--prediction-root", str(pred_root),
            "--engine", args.engine,
            "--log-level", "WARNING",
        ],
        check=True,
    )

    eval_json = pred_root / args.engine / "evaluation.json"
    data = json.loads(eval_json.read_text(encoding="utf-8"))
    print(json.dumps(data["metrics"], indent=2))

    if args.copy_eval_to:
        dest = Path(args.copy_eval_to)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(eval_json.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Copied evaluation.json -> {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
