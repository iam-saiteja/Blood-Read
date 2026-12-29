# bloodread (Go wrapper)

Zero-dependency, CGo-free Go wrapper around the native `bloodread` binary.

```go
md, err := bloodread.ReadMarkdown(ctx, "report.pdf")
ast, err := bloodread.ReadJSON(ctx, "report.pdf")
```

Resolves `BLOODREAD_BIN` or `PATH` (or pass an explicit binary via `ReadMarkdownWith` / `ReadJSONWith`).
