# bloodread (Rust wrapper)

Zero-dependency Rust crate wrapping the native `bloodread` binary (`PDF`, `DOCX`, `XLSX`, `PPTX`, `EPUB`, `HTML`, `CSV`, `TSV` → Markdown & JSON AST).

```rust
let md = bloodread::read_markdown("report.pdf")?;
let json_ast = bloodread::read_json("report.pdf")?;
```

Resolves `BLOODREAD_BIN`, `PATH`, or an explicit path via `read_markdown_with` / `read_json_with`.
