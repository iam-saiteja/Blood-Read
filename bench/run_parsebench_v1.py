#!/usr/bin/env python3
"""Reproducible runner for llamaindex/ParseBench v1 deterministic dimensions.

Invokes ParseBench's own unmodified `TEDSMetric` (with numba if installed) and
`create_test_rule` evaluators on `table.jsonl`, `text_formatting.jsonl`, and
optionally `text_content.jsonl`.

Usage:
  python bench/run_parsebench_v1.py \
    --bloodread dist/bloodread-opt3 \
    --pb-repo /path/to/ParseBench \
    --pb-data /path/to/llamaindex-ParseBench-dataset \
    --dimensions tables,formatting \
    --styles \
    --out-json bench/parsebench_v1_results.json
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import signal
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path


class _Timeout(BaseException):
    pass


def _alarm_handler(signum, frame):
    raise _Timeout()


def md_to_html_tables(md_lib, md_text: str) -> str:
    if not md_text.strip():
        return ""
    raw_tables: list[str] = []

    def save_tbl(m):
        raw_tables.append(m.group(0))
        return f"\n\nZXQRAWTBL{len(raw_tables) - 1}ZXQ\n\n"

    tmp = re.sub(r"<table[^>]*>.*?</table>", save_tbl, md_text, flags=re.I | re.S)
    html_out = md_lib.markdown(tmp, extensions=["tables"])
    for i, rt in enumerate(raw_tables):
        html_out = html_out.replace(f"<p>ZXQRAWTBL{i}ZXQ</p>", rt).replace(f"ZXQRAWTBL{i}ZXQ", rt)
    return html_out


def main() -> int:
    ap = argparse.ArgumentParser(description="Run ParseBench v1 deterministic evaluators on bloodread")
    ap.add_argument("--bloodread", required=True, help="Path to bloodread binary")
    ap.add_argument("--pb-repo", required=True, help="Path to run-llama/ParseBench clone")
    ap.add_argument("--pb-data", required=True, help="Path to llamaindex/ParseBench HF dataset")
    ap.add_argument("--dimensions", default="tables,formatting", help="Comma-separated: tables,formatting,content")
    ap.add_argument("--styles", action="store_true", help="Pass --styles to bloodread")
    ap.add_argument("--table-timeout", type=int, default=0, help="Per-table TEDS alarm timeout in seconds (0 = no timeout)")
    ap.add_argument("--out-json", required=True, help="Output JSON summary path")
    args = ap.parse_args()

    sys.path.insert(0, str(Path(args.pb_repo).resolve() / "src"))
    import markdown as md_lib  # type: ignore
    from parse_bench.evaluation.metrics.parse.rules_base import RuleNotApplicable  # type: ignore
    from parse_bench.evaluation.metrics.parse.teds_metric import TEDSMetric, TEDS_CONTENT, TEDS_STRUCT  # type: ignore
    from parse_bench.evaluation.metrics.parse.test_rules import create_test_rule  # type: ignore

    pb_data = Path(args.pb_data).resolve()
    dims = {d.strip().lower() for d in args.dimensions.split(",") if d.strip()}
    extra = ["--styles"] if args.styles else []
    signal.signal(signal.SIGALRM, _alarm_handler)

    cache: dict[str, tuple[bool, str]] = {}

    def get_md(rel: str) -> tuple[bool, str]:
        if rel not in cache:
            pdf_p = pb_data / rel
            if not pdf_p.exists():
                return False, ""
            proc = subprocess.run(
                [args.bloodread, *extra, str(pdf_p)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
            )
            cache[rel] = (proc.returncode == 0, proc.stdout if proc.returncode == 0 else "")
        return cache[rel]

    report: dict = {"benchmark": "llamaindex/ParseBench (v1)", "styles_flag": args.styles, "dimensions": {}}

    if "tables" in dims:
        rows = [json.loads(l) for l in (pb_data / "table.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        metric = TEDSMetric(variants={TEDS_CONTENT, TEDS_STRUCT})
        sc_c, sc_s, born_c, born_s = [], [], [], []
        ok_c, ok_s = [], []
        timed_out_pdfs: list[str] = []
        scanned = no_tbl = timeouts = scorer_errors = errors = 0
        for row in rows:
            ok, pred_md = get_md(row["pdf"])
            if not ok:
                errors += 1
                sc_c.append(0.0); sc_s.append(0.0)
                continue
            is_born = len(pred_md.strip()) >= 20
            if not is_born:
                scanned += 1
            exp_md = row.get("expected_markdown") or ""
            exp_html = exp_md if "<table" in exp_md.lower() else md_to_html_tables(md_lib, exp_md)
            pred_html = md_to_html_tables(md_lib, pred_md)
            if "<table" not in pred_html.lower():
                no_tbl += 1
                sc_c.append(0.0); sc_s.append(0.0)
                ok_c.append(0.0); ok_s.append(0.0)
                if is_born:
                    born_c.append(0.0); born_s.append(0.0)
                continue
            try:
                if args.table_timeout > 0:
                    signal.alarm(args.table_timeout)
                with contextlib.redirect_stdout(io.StringIO()):
                    mvals = metric.compute(expected=exp_html, actual=pred_html)
                signal.alarm(0)
                mmap = {m.metric_name: float(m.value) for m in mvals}
                vc, vs = mmap.get(TEDS_CONTENT, 0.0), mmap.get(TEDS_STRUCT, 0.0)
                sc_c.append(vc); sc_s.append(vs)
                ok_c.append(vc); ok_s.append(vs)
                if is_born:
                    born_c.append(vc); born_s.append(vs)
            except _Timeout:
                signal.alarm(0)
                timeouts += 1
                timed_out_pdfs.append(row["pdf"])
                sc_c.append(0.0); sc_s.append(0.0)
                if is_born:
                    born_c.append(0.0); born_s.append(0.0)
            except Exception:
                signal.alarm(0)
                scorer_errors += 1
                sc_c.append(0.0); sc_s.append(0.0)
                if is_born:
                    born_c.append(0.0); born_s.append(0.0)
        n = max(1, len(sc_c))
        n_ok = max(1, len(ok_c))
        nb = max(1, len(born_c))
        report["dimensions"]["tables"] = {
            "total_rows": len(rows),
            "scored_all": len(sc_c),
            "scored_without_timeouts": len(ok_c),
            "table_timeout_s": args.table_timeout,
            "parse_errors": errors,
            "likely_scanned_lt20chars": scanned,
            "no_table_predicted": no_tbl,
            "scorer_timeouts": timeouts,
            "scorer_errors": scorer_errors,
            "teds_all_pct": round(sum(sc_c) / n * 100.0, 2),
            "teds_struct_all_pct": round(sum(sc_s) / n * 100.0, 2),
            "teds_scored_only_pct": round(sum(ok_c) / n_ok * 100.0, 2),
            "teds_struct_scored_only_pct": round(sum(ok_s) / n_ok * 100.0, 2),
            "teds_non_empty_pct": round(sum(born_c) / nb * 100.0, 2),
            "teds_struct_non_empty_pct": round(sum(born_s) / nb * 100.0, 2),
            "timed_out_pdfs": timed_out_pdfs,
        }

    for key, fname in [("formatting", "text_formatting.jsonl"), ("content", "text_content.jsonl")]:
        if key not in dims:
            continue
        by_pdf: dict[str, list[tuple[str, str]]] = defaultdict(list)
        with (pb_data / fname).open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    if r.get("pdf"):
                        by_pdf[r["pdf"]].append((r.get("type", ""), r.get("rule", "{}")))
        by_type: dict[str, list[float]] = defaultdict(list)
        doc_scores, born_scores = [], []
        skipped = timeouts = 0
        for pdf_rel in sorted(by_pdf.keys()):
            ok, pred_md = get_md(pdf_rel)
            if not ok:
                doc_scores.append(0.0)
                continue
            is_born = len(pred_md.strip()) >= 20
            hits = []
            for rt, rr in by_pdf[pdf_rel]:
                try:
                    obj = json.loads(rr) if isinstance(rr, str) else rr
                    if not isinstance(obj, dict):
                        skipped += 1
                        continue
                    spec = dict(obj)
                    spec["type"] = rt
                    signal.alarm(5)
                    val = create_test_rule(spec).run(pred_md)
                    signal.alarm(0)
                    sc = float(val[0]) if isinstance(val, tuple) else (1.0 if val is True else (0.0 if val is False else float(val)))
                    by_type[rt].append(sc)
                    hits.append(sc)
                except RuleNotApplicable:
                    signal.alarm(0)
                except _Timeout:
                    signal.alarm(0)
                    timeouts += 1
                    by_type[rt].append(0.0)
                    hits.append(0.0)
                except Exception:
                    signal.alarm(0)
                    skipped += 1
                    by_type[rt].append(0.0)
                    hits.append(0.0)
            if hits:
                dm = sum(hits) / len(hits)
                doc_scores.append(dm)
                if is_born:
                    born_scores.append(dm)
            else:
                doc_scores.append(0.0)
                if is_born:
                    born_scores.append(0.0)
        report["dimensions"][key] = {
            "total_pdfs": len(by_pdf),
            "evaluated_docs": len(doc_scores),
            "doc_mean_pct": round(sum(doc_scores) / max(1, len(doc_scores)) * 100.0, 2),
            "doc_mean_non_empty_pct": round(sum(born_scores) / max(1, len(born_scores)) * 100.0, 2),
            "skipped_rules": skipped,
            "timeouts": timeouts,
            "by_rule_type": {
                k: {"count": len(v), "score_pct": round(sum(v) / len(v) * 100.0, 2)}
                for k, v in sorted(by_type.items(), key=lambda kv: -len(kv[1]))
            },
        }

    out = Path(args.out_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
