#!/usr/bin/env python3
"""Optional, pluggable Tier-1 escalation wrapper for bloodread.

Keeps bloodread's core binary 100% deterministic, zero-dependency, and sub-MB.
Runs `bloodread --json <input>` as Tier 0, inspects per-page `flags` and
`confidence`, and ONLY escalates pages marked `scanned`, `empty`,
`garbled_cmap`, or `complex_table` (or below `--min-confidence`) to an
external OCR/VLM CLI command or OpenAI-compatible vision endpoint.

Zero third-party Python dependencies required.

Usage examples:
  # Inspect which pages would escalate (no external calls):
  python3 examples/tier1_escalate.py report.pdf --dry-run

  # Escalate flagged pages to a custom CLI command ({input} and {page} substituted):
  python3 examples/tier1_escalate.py report.pdf --cmd "tesseract-page {input} {page}"

  # Escalate flagged pages to an OpenAI-compatible VLM endpoint:
  # (Requires caller-supplied --render-cmd to convert page N to PNG bytes.)
  python3 examples/tier1_escalate.py report.pdf \\
      --vlm-url http://localhost:11434/v1/chat/completions \\
      --vlm-model qwen2.5-vl \\
      --render-cmd "pdftoppm -png -f {page} -l {page} -singlefile {input} {out_prefix}"
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shlex
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ESCALATION_FLAGS = {"scanned", "empty", "garbled_cmap", "complex_table"}


def run_tier0(bloodread_bin: str, input_path: str) -> dict:
    proc = subprocess.run(
        [bloodread_bin, "--json", input_path],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"bloodread failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def render_block_md(blk: dict) -> str:
    kind = blk.get("kind")
    level = int(blk.get("level", 0) or 0)
    if kind == "heading":
        lvl = min(6, max(1, level))
        return f"{'#' * lvl} {blk.get('text', '')}"
    if kind == "paragraph":
        return blk.get("text", "")
    if kind == "list_item":
        return f"{'  ' * level}- {blk.get('text', '')}"
    if kind == "code":
        text = blk.get("text", "")
        nl = "" if text.endswith("\n") else "\n"
        return f"```\n{text}{nl}```"
    if kind == "quote":
        return f"> {blk.get('text', '')}"
    if kind == "table":
        html = blk.get("html")
        if html:
            return html
        rows = blk.get("rows") or []
        if not rows:
            return ""
        ncols = max((len(r) for r in rows), default=0)
        if ncols == 0:
            return ""
        lines = []
        for idx, row in enumerate(rows):
            padded = [str(row[c]).replace("|", "\\|").replace("\n", " ") if c < len(row) else "" for c in range(ncols)]
            lines.append("| " + " | ".join(padded) + " |")
            if idx == 0:
                lines.append("|" + " --- |" * ncols)
        return "\n".join(lines)
    return blk.get("text", "")


def render_page_md(page: dict) -> str:
    parts = [render_block_md(b) for b in page.get("blocks", [])]
    return "\n\n".join(p for p in parts if p)


def should_escalate(page: dict, min_conf: int, trigger_flags: set[str]) -> list[str]:
    flags = set(page.get("flags") or [])
    reasons = sorted(flags & trigger_flags)
    conf = int(page.get("confidence", 100))
    if conf < min_conf and f"confidence<{min_conf}" not in reasons:
        reasons.append(f"confidence<{min_conf}")
    return reasons


def escalate_via_cmd(cmd_template: str, input_path: str, page_index: int) -> str:
    formatted = cmd_template.format(input=input_path, page=page_index)
    args = shlex.split(formatted)
    proc = subprocess.run(args, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Tier-1 command failed on page {page_index}: {proc.stderr.strip()}")
    return proc.stdout.strip()


def escalate_via_vlm(
    vlm_url: str,
    vlm_model: str,
    render_cmd: str,
    input_path: str,
    page_index: int,
    api_key: str | None,
) -> str:
    with tempfile.TemporaryDirectory(prefix="bloodread_t1_") as td:
        out_prefix = str(Path(td) / "page")
        formatted = render_cmd.format(input=input_path, page=page_index, out_prefix=out_prefix)
        proc = subprocess.run(shlex.split(formatted), capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"render-cmd failed on page {page_index}: {proc.stderr.strip()}")
        png_path = Path(f"{out_prefix}.png")
        if not png_path.exists():
            matches = sorted(Path(td).glob("*.png"))
            if not matches:
                raise RuntimeError(f"render-cmd produced no PNG for page {page_index}")
            png_path = matches[0]
        b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")

    payload = {
        "model": vlm_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Transcribe this document page into clean GitHub-flavored Markdown. Preserve headings, lists, and tables (use HTML colspan/rowspan if merged). Output Markdown only.",
                    },
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                ],
            }
        ],
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(vlm_url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"].strip()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pluggable Tier-1 escalation wrapper for bloodread")
    ap.add_argument("input", help="Path to document (PDF, DOCX, XLSX, PPTX, EPUB, HTML, CSV, TSV)")
    ap.add_argument("--bin", dest="bloodread_bin", default="bloodread", help="Path to bloodread binary")
    ap.add_argument("--min-confidence", type=int, default=70, help="Escalate pages below this confidence (default: 70)")
    ap.add_argument(
        "--flags",
        default=",".join(sorted(ESCALATION_FLAGS)),
        help="Comma-separated page flags that trigger escalation",
    )
    ap.add_argument("--cmd", help="External CLI command template using {input} and {page}")
    ap.add_argument("--vlm-url", help="OpenAI-compatible chat/completions URL")
    ap.add_argument("--vlm-model", default="qwen2.5-vl", help="VLM model name")
    ap.add_argument("--render-cmd", help="Command rendering {page} of {input} to {out_prefix}.png")
    ap.add_argument("--api-key-env", default="OPENAI_API_KEY", help="Env var holding VLM bearer token")
    ap.add_argument("--dry-run", action="store_true", help="Report escalation decisions as JSON without calling Tier 1")
    ap.add_argument("--out", help="Write merged Markdown to file instead of stdout")
    args = ap.parse_args(argv)

    trigger_flags = {f.strip() for f in args.flags.split(",") if f.strip()}
    doc = run_tier0(args.bloodread_bin, args.input)
    pages = doc.get("pages", [])
    api_key = os.environ.get(args.api_key_env)

    decisions = []
    rendered_pages = []
    for page in pages:
        idx = int(page.get("index", 0))
        reasons = should_escalate(page, args.min_confidence, trigger_flags)
        decisions.append({
            "page": idx,
            "confidence": page.get("confidence", 100),
            "flags": page.get("flags", []),
            "escalate": bool(reasons),
            "reasons": reasons,
        })
        if args.dry_run:
            continue
        if reasons and args.cmd:
            rendered_pages.append(escalate_via_cmd(args.cmd, args.input, idx))
        elif reasons and args.vlm_url:
            if not args.render_cmd:
                raise SystemExit("--vlm-url requires --render-cmd")
            rendered_pages.append(escalate_via_vlm(args.vlm_url, args.vlm_model, args.render_cmd, args.input, idx, api_key))
        else:
            rendered_pages.append(render_page_md(page))

    if args.dry_run:
        summary = {
            "source": doc.get("source"),
            "format": doc.get("format"),
            "page_count": len(pages),
            "tier0_pages": sum(1 for d in decisions if not d["escalate"]),
            "tier1_pages": sum(1 for d in decisions if d["escalate"]),
            "pages": decisions,
        }
        print(json.dumps(summary, indent=2))
        return 0

    merged = "\n\n---\n\n".join(p for p in rendered_pages if p) + ("\n" if rendered_pages else "")
    if args.out:
        Path(args.out).write_text(merged, encoding="utf-8")
    else:
        sys.stdout.write(merged)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
