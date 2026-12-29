#!/usr/bin/env python3
"""Reproducible multi-PDF benchmark harness for bloodread and competitors.

Usage:
  python3 bench/run_bench.py --bloodread /path/to/bloodread --download
  python3 bench/run_bench.py --bloodread /path/to/bloodread --corpus /path/to/dp-bench-pdfs --gt-dir /path/to/gt-md
"""

import argparse
import json
import os
import re
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path


def download_corpus(corpus_file: Path, cache_dir: Path) -> list[dict]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    items = json.loads(corpus_file.read_text(encoding="utf-8"))
    ready = []
    for item in items:
        dest = cache_dir / f"{item['id']}.pdf"
        if not dest.exists() or dest.stat().st_size < 1024:
            print(f"[download] {item['id']} -> {dest}")
            try:
                req = urllib.request.Request(item["url"], headers={"User-Agent": "bloodread-bench/0.1"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    dest.write_bytes(resp.read())
            except Exception as e:
                print(f"[skip] {item['id']}: {e}", file=sys.stderr)
                continue
        if dest.exists() and dest.read_bytes()[:5] == b"%PDF-":
            entry = dict(item)
            entry["path"] = str(dest)
            entry["size_bytes"] = dest.stat().st_size
            ready.append(entry)
    return ready


def load_local_corpus(corpus_dir: Path) -> list[dict]:
    items = []
    for p in sorted(corpus_dir.glob("*.pdf")):
        items.append({
            "id": p.stem,
            "genre": "local",
            "pages": 0,
            "path": str(p),
            "size_bytes": p.stat().st_size,
            "expect_contains": [],
        })
    return items


def run_cmd_measured(cmd: list[str], timeout_s: int = 30) -> tuple[int, str, float, float]:
    """Return (returncode, stdout_text, elapsed_sec, peak_rss_mb)."""
    t0 = time.perf_counter()
    try:
        # Use /usr/bin/time -f "%M" when available for accurate per-child RSS.
        if Path("/usr/bin/time").exists():
            with tempfile.NamedTemporaryFile(mode="r", delete=False) as tf:
                rss_file = tf.name
            try:
                proc = subprocess.run(
                    ["/usr/bin/time", "-f", "%M", "-o", rss_file, *cmd],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=timeout_s,
                )
                elapsed = time.perf_counter() - t0
                rss_kb = 0.0
                try:
                    raw_rss = Path(rss_file).read_text().strip().splitlines()
                    if raw_rss:
                        rss_kb = float(raw_rss[-1])
                except Exception:
                    pass
                return proc.returncode, proc.stdout.decode("utf-8", errors="replace"), elapsed, rss_kb / 1024.0
            finally:
                try:
                    os.unlink(rss_file)
                except OSError:
                    pass
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout_s)
        elapsed = time.perf_counter() - t0
        return proc.returncode, proc.stdout.decode("utf-8", errors="replace"), elapsed, 0.0
    except subprocess.TimeoutExpired:
        return 124, "", float(timeout_s), 0.0


def text_metrics(md: str, expected: list[str]) -> dict:
    lines = md.splitlines()
    non_empty = [ln.strip() for ln in lines if ln.strip() and ln.strip() != "---"]
    tiny = sum(1 for ln in non_empty if len(ln) <= 3)
    table_seps = sum(1 for ln in non_empty if re.match(r"^\|\s*---", ln))
    headings = sum(1 for ln in non_empty if re.match(r"^#{1,6}\s+\S", ln))
    fffd = md.count("\ufffd")
    hits = sum(1 for tok in expected if tok in md)
    return {
        "bytes": len(md.encode("utf-8")),
        "lines": len(non_empty),
        "headings": headings,
        "tables": table_seps,
        "tiny_line_ratio": round(tiny / max(len(non_empty), 1), 3),
        "replacement_chars": fffd,
        "expect_hit": f"{hits}/{len(expected)}" if expected else "-",
        "expect_ok": hits == len(expected),
    }


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def extract_headings(md: str) -> set[str]:
    return {norm_text(re.sub(r"^#{1,6}\s+", "", ln)) for ln in md.splitlines() if re.match(r"^#{1,6}\s+\S", ln)}


def heading_f1(pred_md: str, gt_md: str) -> float:
    p = extract_headings(pred_md)
    g = extract_headings(gt_md)
    if not g:
        return 1.0 if not p else 0.0
    if not p:
        return 0.0
    inter = len(p & g)
    return (2.0 * inter) / (len(p) + len(g))


def detect_tools(bloodread_bin: str) -> dict[str, list[str]]:
    tools: dict[str, list[str]] = {"bloodread": [bloodread_bin]}
    if shutil.which("pdftotext"):
        tools["pdftotext"] = ["pdftotext", "-layout", "{pdf}", "-"]
    if shutil.which("markitdown"):
        tools["markitdown"] = ["markitdown", "{pdf}"]
    if shutil.which("pdf_oxide"):
        tools["pdf_oxide"] = ["pdf_oxide", "{pdf}"]
    if shutil.which("weavon"):
        tools["weavon"] = ["weavon", "extract", "{pdf}"]
    return tools


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bloodread", required=True, help="Path to bloodread binary")
    ap.add_argument("--corpus-file", default="bench/corpus.json")
    ap.add_argument("--cache-dir", default=os.path.expanduser("~/.cache/bloodread_bench"))
    ap.add_argument("--corpus", help="Optional local directory of PDFs (e.g. DP-Bench / opendataloader-bench)")
    ap.add_argument("--gt-dir", help="Optional directory of ground-truth <id>.md files")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out-json", default="bench/results.json")
    args = ap.parse_args()

    if args.corpus:
        docs = load_local_corpus(Path(args.corpus))
    elif args.download:
        docs = download_corpus(Path(args.corpus_file), Path(args.cache_dir))
    else:
        docs = []
        cache = Path(args.cache_dir)
        for item in json.loads(Path(args.corpus_file).read_text(encoding="utf-8")):
            p = cache / f"{item['id']}.pdf"
            if p.exists():
                entry = dict(item)
                entry["path"] = str(p)
                entry["size_bytes"] = p.stat().st_size
                docs.append(entry)

    if not docs:
        print("No PDFs found. Pass --download or --corpus <dir>.", file=sys.stderr)
        return 1

    tools = detect_tools(args.bloodread)
    bin_size_bytes = Path(args.bloodread).stat().st_size if Path(args.bloodread).exists() else 0
    report = {
        "bloodread_binary_bytes": bin_size_bytes,
        "detected_tools": list(tools.keys()),
        "docs": [],
    }

    print(f"bloodread binary: {bin_size_bytes / 1024:.1f} KB | tools: {', '.join(tools.keys())}\n")
    print("| Doc | Tool | Status | Median ms | ms/pg | Peak RSS MB | Bytes | Headings | Tables | Tiny% | Expect | Nid-sim | H-F1 |")
    print("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: |")

    gt_dir = Path(args.gt_dir) if args.gt_dir else None
    for doc in docs:
        doc_rec = {"id": doc["id"], "genre": doc["genre"], "pages": doc["pages"], "size_bytes": doc["size_bytes"], "results": {}}
        gt_md = None
        if gt_dir:
            gp = gt_dir / f"{doc['id']}.md"
            if gp.exists():
                gt_md = gp.read_text(encoding="utf-8", errors="replace")

        for tname, tmpl in tools.items():
            cmd = [c.replace("{pdf}", doc["path"]) for c in tmpl] if tname != "bloodread" else [args.bloodread, doc["path"]]
            times = []
            rss_vals = []
            rc = 0
            out_md = ""
            for _ in range(max(1, args.runs)):
                rc, out_md, elapsed, rss_mb = run_cmd_measured(cmd)
                times.append(elapsed * 1000.0)
                if rss_mb > 0:
                    rss_vals.append(rss_mb)
                if rc != 0:
                    break
            med_ms = statistics.median(times) if times else 0.0
            peak_rss = max(rss_vals) if rss_vals else 0.0
            ms_pg = (med_ms / doc["pages"]) if doc["pages"] > 0 else 0.0
            tm = text_metrics(out_md, doc.get("expect_contains", []))
            nid = round(SequenceMatcher(None, norm_text(out_md)[:20000], norm_text(gt_md)[:20000]).ratio(), 3) if gt_md else None
            hf1 = round(heading_f1(out_md, gt_md), 3) if gt_md else None
            status = "OK" if rc == 0 else f"ERR({rc})"
            doc_rec["results"][tname] = {
                "status": status,
                "median_ms": round(med_ms, 2),
                "ms_per_page": round(ms_pg, 2),
                "peak_rss_mb": round(peak_rss, 2),
                **tm,
                "nid_sim": nid,
                "heading_f1": hf1,
            }
            print(
                f"| {doc['id']} | {tname} | {status} | {med_ms:.1f} | {ms_pg:.2f} | {peak_rss:.2f} | "
                f"{tm['bytes']} | {tm['headings']} | {tm['tables']} | {tm['tiny_line_ratio']*100:.1f}% | "
                f"{tm['expect_hit']} | {nid if nid is not None else '-'} | {hf1 if hf1 is not None else '-'} |"
            )
        report["docs"].append(doc_rec)

    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved JSON report -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
