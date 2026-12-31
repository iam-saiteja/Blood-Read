"""Zero-dependency Python wrapper for bloodread.

Calls the native `bloodread` binary (resolved from `BLOODREAD_BIN`, an explicit
`binary=` argument, or `PATH`). Also exposes optional lazy helpers for
LangChain (`load_langchain_docs`) and LlamaIndex (`load_llamaindex_docs`).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import warnings
from pathlib import Path
from typing import Any

__all__ = [
    "BloodReadError",
    "resolve_binary",
    "read_markdown",
    "read_json",
    "read_doc",
    "load_langchain_docs",
    "load_llamaindex_docs",
]

__version__ = "0.4.2"

_FATAL_WARNING_MARKERS = (
    "warning: encrypted PDF",
    "warning: unsupported PDF stream filter",
)


class BloodReadError(RuntimeError):
    """Raised when the bloodread binary cannot be found or exits non-zero."""


def resolve_binary(binary: str | Path | None = None) -> str:
    if binary is not None:
        return str(binary)
    env_bin = os.environ.get("BLOODREAD_BIN")
    if env_bin:
        return env_bin
    found = shutil.which("bloodread")
    if found:
        return found
    raise BloodReadError(
        "bloodread binary not found. Install it on PATH, set BLOODREAD_BIN, or pass binary=..."
    )


def _run(
    path: str | Path,
    extra_args: list[str],
    binary: str | Path | None = None,
    *,
    strict: bool = False,
) -> str:
    exe = resolve_binary(binary)
    cmd = [exe, *extra_args, str(path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)
    if proc.returncode != 0:
        detail = proc.stderr.strip() or f"exit code {proc.returncode}"
        raise BloodReadError(f"bloodread failed for {path}: {detail}")
    stderr_txt = proc.stderr.strip()
    if stderr_txt:
        if strict and any(m in stderr_txt for m in _FATAL_WARNING_MARKERS):
            raise BloodReadError(f"bloodread cannot cleanly extract {path}: {stderr_txt}")
        warnings.warn(f"bloodread warning for {path}: {stderr_txt}", UserWarning, stacklevel=3)
    return proc.stdout


def read_markdown(
    path: str | Path,
    *,
    binary: str | Path | None = None,
    strict: bool = True,
) -> str:
    """Parse a PDF, DOCX, XLSX, PPTX, EPUB, HTML, CSV, or TSV file to Markdown.

    By default (`strict=True`), raises `BloodReadError` on `encrypted` or
    `unsupported_filter` PDFs instead of silently returning an empty string.
    Non-fatal warnings (`unmapped_font`, `garbled_cmap`, `truncated`) are
    forwarded via `warnings.warn()`.
    """
    return _run(path, [], binary=binary, strict=strict)


def read_json(
    path: str | Path,
    *,
    binary: str | Path | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """Parse a document into bloodread's canonical JSON AST dictionary.

    By default (`strict=False`), forwards stderr diagnostics via `warnings.warn()`
    and still returns the structured AST (including `confidence` and `flags`).
    """
    raw = _run(path, ["--json"], binary=binary, strict=strict)
    return json.loads(raw)


def read_doc(path: str | Path, *, binary: str | Path | None = None) -> dict[str, Any]:
    """Alias for read_json()."""
    return read_json(path, binary=binary)


def _render_page_md(page: dict[str, Any]) -> str:
    parts: list[str] = []
    for blk in page.get("blocks", []):
        kind = blk.get("kind")
        level = int(blk.get("level", 0) or 0)
        if kind == "heading":
            parts.append(f"{'#' * min(6, max(1, level))} {blk.get('text', '')}")
        elif kind == "list_item":
            parts.append(f"{'  ' * level}- {blk.get('text', '')}")
        elif kind == "code":
            txt = blk.get("text", "")
            parts.append(f"```\n{txt}{'' if txt.endswith(chr(10)) else chr(10)}```")
        elif kind == "quote":
            parts.append(f"> {blk.get('text', '')}")
        elif kind == "table":
            if blk.get("html"):
                parts.append(blk["html"])
            else:
                rows = blk.get("rows") or []
                if rows:
                    ncols = max(len(r) for r in rows)
                    if ncols > 0:
                        lines = []
                        for i, row in enumerate(rows):
                            cells = [
                                str(row[c]).replace("|", "\\|").replace("\n", " ") if c < len(row) else ""
                                for c in range(ncols)
                            ]
                            lines.append("| " + " | ".join(cells) + " |")
                            if i == 0:
                                lines.append("|" + " --- |" * ncols)
                        parts.append("\n".join(lines))
        else:
            txt = blk.get("text", "")
            if txt:
                parts.append(txt)
    return "\n\n".join(parts)


def load_langchain_docs(path: str | Path, *, binary: str | Path | None = None) -> list[Any]:
    """Return one LangChain `Document` per page (requires `langchain-core`)."""
    from langchain_core.documents import Document  # type: ignore

    ast = read_json(path, binary=binary)
    return [
        Document(
            page_content=_render_page_md(page),
            metadata={
                "source": ast.get("source", str(path)),
                "format": ast.get("format"),
                "page": page.get("index"),
                "confidence": page.get("confidence"),
                "flags": page.get("flags", []),
            },
        )
        for page in ast.get("pages", [])
    ]


def load_llamaindex_docs(path: str | Path, *, binary: str | Path | None = None) -> list[Any]:
    """Return one LlamaIndex `Document` per page (requires `llama-index-core`)."""
    from llama_index.core.schema import Document  # type: ignore

    ast = read_json(path, binary=binary)
    return [
        Document(
            text=_render_page_md(page),
            metadata={
                "source": ast.get("source", str(path)),
                "format": ast.get("format"),
                "page": page.get("index"),
                "confidence": page.get("confidence"),
                "flags": page.get("flags", []),
            },
        )
        for page in ast.get("pages", [])
    ]
