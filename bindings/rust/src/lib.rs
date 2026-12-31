//! Thin, zero-dependency Rust wrapper for the `bloodread` CLI binary.
//!
//! Parses `PDF`, `DOCX`, `XLSX`, `PPTX`, `EPUB`, `HTML`, `CSV`, and `TSV`
//! into Markdown or canonical JSON AST strings by invoking `bloodread`
//! (resolved from `BLOODREAD_BIN` or `PATH`, or passed explicitly).

use std::env;
use std::fmt;
use std::path::Path;
use std::process::Command;

#[derive(Debug)]
pub struct Error {
    pub message: String,
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl std::error::Error for Error {}

fn resolve_bin(explicit: Option<&Path>) -> String {
    if let Some(p) = explicit {
        return p.to_string_lossy().into_owned();
    }
    env::var("BLOODREAD_BIN").unwrap_or_else(|_| "bloodread".to_string())
}

const FATAL_WARNINGS: &[&str] = &[
    "warning: encrypted PDF",
    "warning: unsupported PDF stream filter",
];

fn run_cli(
    path: &Path,
    args: &[&str],
    explicit_bin: Option<&Path>,
    strict: bool,
) -> Result<String, Error> {
    let bin = resolve_bin(explicit_bin);
    let output = Command::new(&bin)
        .args(args)
        .arg(path)
        .output()
        .map_err(|e| Error {
            message: format!("failed to spawn `{bin}`: {e}"),
        })?;
    let stderr = String::from_utf8_lossy(&output.stderr).trim().to_string();
    if !output.status.success() {
        return Err(Error {
            message: if stderr.is_empty() {
                format!("`{bin}` exited with status {}", output.status)
            } else {
                stderr
            },
        });
    }
    if !stderr.is_empty() {
        if strict && FATAL_WARNINGS.iter().any(|m| stderr.contains(m)) {
            return Err(Error { message: stderr });
        }
        eprintln!("{stderr}");
    }
    String::from_utf8(output.stdout).map_err(|e| Error {
        message: format!("invalid UTF-8 output from `{bin}`: {e}"),
    })
}

/// Parse a document into GitHub-flavored Markdown (HTML tables emitted when colspan/rowspan > 1).
/// Returns `Err` for `encrypted` or `unsupported_filter` PDFs instead of silently returning `""`.
pub fn read_markdown<P: AsRef<Path>>(path: P) -> Result<String, Error> {
    run_cli(path.as_ref(), &[], None, true)
}

/// Parse a document into canonical JSON AST text (preserves flags/confidence on flagged pages).
pub fn read_json<P: AsRef<Path>>(path: P) -> Result<String, Error> {
    run_cli(path.as_ref(), &["--json"], None, false)
}

/// Parse using an explicit path to the `bloodread` binary.
pub fn read_markdown_with<P: AsRef<Path>, B: AsRef<Path>>(path: P, binary: B) -> Result<String, Error> {
    run_cli(path.as_ref(), &[], Some(binary.as_ref()), true)
}

/// Parse to JSON AST using an explicit path to the `bloodread` binary.
pub fn read_json_with<P: AsRef<Path>, B: AsRef<Path>>(path: P, binary: B) -> Result<String, Error> {
    run_cli(path.as_ref(), &["--json"], Some(binary.as_ref()), false)
}
