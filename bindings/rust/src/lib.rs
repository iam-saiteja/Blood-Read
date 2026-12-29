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

fn run_cli(path: &Path, args: &[&str], explicit_bin: Option<&Path>) -> Result<String, Error> {
    let bin = resolve_bin(explicit_bin);
    let output = Command::new(&bin)
        .args(args)
        .arg(path)
        .output()
        .map_err(|e| Error {
            message: format!("failed to spawn `{bin}`: {e}"),
        })?;
    if !output.status.success() {
        let stderr = String::from_utf8_lossy(&output.stderr).trim().to_string();
        return Err(Error {
            message: if stderr.is_empty() {
                format!("`{bin}` exited with status {}", output.status)
            } else {
                stderr
            },
        });
    }
    String::from_utf8(output.stdout).map_err(|e| Error {
        message: format!("invalid UTF-8 output from `{bin}`: {e}"),
    })
}

/// Parse a document into GitHub-flavored Markdown (HTML tables emitted when colspan/rowspan > 1).
pub fn read_markdown<P: AsRef<Path>>(path: P) -> Result<String, Error> {
    run_cli(path.as_ref(), &[], None)
}

/// Parse a document into canonical JSON AST text.
pub fn read_json<P: AsRef<Path>>(path: P) -> Result<String, Error> {
    run_cli(path.as_ref(), &["--json"], None)
}

/// Parse using an explicit path to the `bloodread` binary.
pub fn read_markdown_with<P: AsRef<Path>, B: AsRef<Path>>(path: P, binary: B) -> Result<String, Error> {
    run_cli(path.as_ref(), &[], Some(binary.as_ref()))
}

/// Parse to JSON AST using an explicit path to the `bloodread` binary.
pub fn read_json_with<P: AsRef<Path>, B: AsRef<Path>>(path: P, binary: B) -> Result<String, Error> {
    run_cli(path.as_ref(), &["--json"], Some(binary.as_ref()))
}
