# bloodread (Node / Bun / WebAssembly wrapper)

Zero-dependency loader for the freestanding `bloodread_lib.wasm` module (`0` Wasm imports, `~107–110 KB` gzip-9). Parses `PDF`, `DOCX`, `XLSX`, `PPTX`, `EPUB`, `HTML`, `CSV`, and `TSV` directly in memory in Node 18+, Bun, Deno, Cloudflare Workers, or browsers.

## Usage

```js
const bloodread = require("bloodread");

await bloodread.init("./bloodread_lib.wasm");
const md = bloodread.parseFileMarkdown("report.pdf");
const ast = bloodread.parseFileJson("report.pdf");
```

Or create an isolated instance from bytes:

```js
const reader = await bloodread.init(wasmBytes);
const md = reader.parseMarkdown(htmlBytes, "page.html");
```
