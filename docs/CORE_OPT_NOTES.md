# Core Engine Optimization Notes (`bloodread` v0.4.1)

Internal measurements from read-only local profiling of `v0.4.1` (`451,328 B` / `440.8 KB` `--opt z`, `720,432 B` / `703.5 KB` `--opt 3`, `348,219 B` raw / `122,849 B` gz-9 `.wasm`). Deferred until needed — revisit whenever optimizing core footprint or bulk throughput.

## Size Breakdown (`--opt z --lto full`)

- **Total code symbols:** `368,437 B` (`359.8 KB`)
  - Blood runtime + stdlib (`std.other` + `blood_rt` / `std.rt`): `118.5 KB` (`32.1%`, compiler floor)
  - PDF engine (`layout` `46.8 KB`, `content/mod` `44.3 KB`, `obj/filters` `15.8 KB`, `cmap` `2.2 KB`): `109.0 KB` (`29.6%`)
  - Other formats (`office` `30.1 KB`, `html/epub/csv` `11.4 KB`): `41.5 KB` (`11.3%`)
  - `std.compress.deflate`: `29.3 KB` (`7.9%`)
  - MCP + `std.json`: `16.7 KB` (`4.5%`)
  - `std.Vec.sort_by` (3 monomorphized copies, `~5.4 KB` each): `16.3 KB` (`4.4%`)
  - `core.zip/xml` + `render` + `libc/crt`: `11.5 KB` (`3.1%`)
- **Non-code ELF metadata:** `.blood_loc` (`26.1 KB`) + `.blood_blame` (`20.3 KB`) = **`46.4 KB`** (`10.5%` of file). Cannot be removed safely via `objcopy` (`PT_LOAD` `ALLOC` segment; only saved `152 B`). Requires a Blood compiler flag.
- **Largest functions:** `parse_pdf` (`32.7 KB`), `extract_tables` (`31.3 KB`), `main` (`11.9 KB`), `parse_docx` (`11.2 KB`), `interpret_content_stream` (`10.5 KB`), `parse_pptx` (`10.4 KB`).
- **Wasm (`348,219 B`):** `95.0%` code (`330,975 B`), `4.2%` data (`14,702 B`).

## Deferred Size Levers

1. Replace the 3 `std.Vec.sort_by` calls with a compact ~25-line helper → **`~12–14 KB` saved** (`~441 → ~427 KB`, plus smaller `.wasm`).
2. Optional build profiles (keep default all-in-one unchanged):
   - No `--mcp` / `std.json` → `~16.7 KB` saved.
   - PDF-only build → `~58 KB` saved (`~370–383 KB` native floor today).
3. Run Binaryen `wasm-opt -Oz` on `bloodread_lib.wasm` → typically **`10–20%` smaller raw** (`~5–10%` gzipped).
4. Upstream Blood compiler flag to omit `.blood_loc` / `.blood_blame` in release builds → **`~46.4 KB` (`-10.5%`)** saved immediately.

## Deferred Speed Levers

Measured across 200 ODL PDFs (`--opt 3`):
- `200× bloodread --version` (pure process spawn + Blood init): **`301.7 ms` (`1.51 ms/call`)**
- `200×` full PDF parse (cold CLI): **`887.8 ms` (`4.44 ms/PDF`)**
- Estimated actual parse work: **`~586 ms` (`~2.93 ms/PDF`)** — **`~34%` is spawn overhead.**

1. **`blood build --pgo generate` / `--pgo use`** (already supported by Blood `0.0.26`) — zero source changes, typically **`+5–15%` faster**.
2. **`bloodread --batch` mode** (read paths from stdin, reuse `InflateScratch` + allocator) — removes the `1.51 ms/PDF` spawn tax (**`~1.5×` bulk throughput**).
3. **De-inline cold branches** in `parse_pdf` (`32.7 KB`) and `extract_tables` (`31.3 KB`) for better i-cache locality.
