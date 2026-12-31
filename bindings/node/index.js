"use strict";

const fs = require("fs");
const path = require("path");

const ERROR_MESSAGES = {
  [-1]: "unsupported format",
  [-2]: "invalid or corrupted archive",
  [-3]: "invalid UTF-8",
  [-4]: "malformed document",
  [-5]: "decompressed entry exceeds safety cap",
  [-6]: "output buffer too small",
};

const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8");

let cachedExports = null;
let cachedInitPromise = null;

function createRunner(exports) {
  if (typeof exports.__wasm_call_ctors === "function") {
    exports.__wasm_call_ctors();
  }

  function invoke(data, filename, asJson) {
    const input = data instanceof Uint8Array ? data : new Uint8Array(data);
    const nameBytes = encoder.encode(filename || "document.pdf");

    const dataPtr = exports.blood_alloc(Math.max(1, input.length), 1);
    const namePtr = exports.blood_alloc(Math.max(1, nameBytes.length), 1);
    const needPtr = exports.blood_alloc(4, 4);

    let outCap = Math.max(4096, input.length * 2 + 1024);
    let outPtr = exports.blood_alloc(outCap, 1);

    try {
      new Uint8Array(exports.memory.buffer, dataPtr, input.length).set(input);
      new Uint8Array(exports.memory.buffer, namePtr, nameBytes.length).set(nameBytes);

      const fn = asJson ? exports.bloodread_parse_json : exports.bloodread_parse_md;
      let rc = fn(dataPtr, input.length, namePtr, nameBytes.length, outPtr, outCap, needPtr);

      if (rc === -6) {
        const needed = new DataView(exports.memory.buffer).getUint32(needPtr, true);
        exports.blood_free(outPtr, outCap);
        outCap = needed + 64;
        outPtr = exports.blood_alloc(outCap, 1);
        rc = fn(dataPtr, input.length, namePtr, nameBytes.length, outPtr, outCap, needPtr);
      }

      if (rc < 0) {
        throw new Error(`bloodread error ${rc}: ${ERROR_MESSAGES[rc] || "unknown error"}`);
      }

      const slice = new Uint8Array(exports.memory.buffer, outPtr, rc);
      return decoder.decode(slice.slice());
    } finally {
      exports.blood_free(dataPtr, Math.max(1, input.length));
      exports.blood_free(namePtr, Math.max(1, nameBytes.length));
      exports.blood_free(outPtr, outCap);
      exports.blood_free(needPtr, 4);
    }
  }

  function reportFlags(ast, throwOnFatal) {
    for (const page of ast.pages || []) {
      const flags = page.flags || [];
      const pNum = page.index;
      if (flags.includes("encrypted")) {
        const msg = `bloodread: encrypted PDF (page ${pNum}); decryption not yet supported`;
        if (throwOnFatal) throw new Error(msg);
        console.warn(msg);
      }
      if (flags.includes("unsupported_filter")) {
        const msg = `bloodread: unsupported PDF stream filter on page ${pNum}`;
        if (throwOnFatal) throw new Error(msg);
        console.warn(msg);
      }
      if (flags.includes("unmapped_font")) {
        console.warn(
          `bloodread: warning: unmapped CID/Type0 font without ToUnicode on page ${pNum} (output may contain garbled glyphs)`
        );
      } else if (flags.includes("garbled_cmap")) {
        console.warn(`bloodread: warning: garbled text encoding detected on page ${pNum}`);
      }
      if (flags.includes("truncated")) {
        console.warn(`bloodread: warning: sheet ${pNum} truncated at safety cap`);
      }
    }
  }

  function escapeMdCell(s) {
    return String(s).replace(/\|/g, "\\|").replace(/[\r\n]/g, " ");
  }

  function renderMdTable(rows) {
    if (!rows || rows.length === 0) return "";
    let cols = 0;
    for (const r of rows) {
      if (r.length > cols) cols = r.length;
    }
    if (cols === 0) return "";
    let out = "";
    for (let r = 0; r < rows.length; r++) {
      const row = rows[r];
      out += "| ";
      for (let c = 0; c < cols; c++) {
        if (c > 0) out += " | ";
        if (c < row.length) out += escapeMdCell(row[c]);
      }
      out += " |\n";
      if (r === 0) {
        out += "|" + " --- |".repeat(cols) + "\n";
      }
    }
    return out;
  }

  function renderDocMd(ast) {
    const pages = ast.pages || [];
    let out = "";
    let wroteAny = false;
    for (let p = 0; p < pages.length; p++) {
      const blocks = pages[p].blocks || [];
      if (pages.length > 1 && blocks.length > 0) {
        if (wroteAny) out += "\n---\n\n";
        wroteAny = false;
      }
      for (let b = 0; b < blocks.length; b++) {
        const blk = blocks[b];
        if (wroteAny) out += "\n";
        const kind = blk.kind;
        const text = blk.text || "";
        if (kind === "heading") {
          const lvl = Math.min(6, Math.max(1, Number(blk.level) || 1));
          out += `${"#".repeat(lvl)} ${text}\n`;
        } else if (kind === "paragraph") {
          out += `${text}\n`;
        } else if (kind === "list_item") {
          const indent = "  ".repeat(Math.max(0, Number(blk.level) || 0));
          out += `${indent}- ${text}\n`;
        } else if (kind === "table") {
          if (blk.html) {
            out += `${blk.html}\n`;
          } else {
            out += renderMdTable(blk.rows);
          }
        } else if (kind === "code") {
          out += "```\n" + text + (text.endsWith("\n") ? "" : "\n") + "```\n";
        } else if (kind === "quote") {
          out += `> ${text}\n`;
        } else {
          out += `${text}\n`;
        }
        wroteAny = true;
      }
    }
    return out;
  }

  function parseMarkdownChecked(data, filename) {
    const ast = JSON.parse(invoke(data, filename, true));
    reportFlags(ast, true);
    return renderDocMd(ast);
  }

  function parseJsonChecked(data, filename) {
    const ast = JSON.parse(invoke(data, filename, true));
    reportFlags(ast, false);
    return ast;
  }

  return {
    parseMarkdown(data, filename) {
      return parseMarkdownChecked(data, filename);
    },
    parseJson(data, filename) {
      return parseJsonChecked(data, filename);
    },
    parseJsonRaw(data, filename) {
      return invoke(data, filename, true);
    },
    parseFileMarkdown(filePath) {
      const buf = fs.readFileSync(filePath);
      return parseMarkdownChecked(buf, path.basename(filePath));
    },
    parseFileJson(filePath) {
      const buf = fs.readFileSync(filePath);
      return parseJsonChecked(buf, path.basename(filePath));
    },
  };
}

/**
 * Initialize the freestanding bloodread Wasm module (zero imports).
 * Accepts a file path, Buffer/Uint8Array, ArrayBuffer, or WebAssembly.Module.
 */
async function init(wasmSource) {
  if (cachedExports && !wasmSource) return cachedExports;
  if (!wasmSource && cachedInitPromise) return cachedInitPromise;

  const loader = (async () => {
    let mod;
    if (wasmSource instanceof WebAssembly.Module) {
      mod = await WebAssembly.instantiate(wasmSource, {});
    } else if (wasmSource instanceof Uint8Array || wasmSource instanceof ArrayBuffer) {
      const res = await WebAssembly.instantiate(wasmSource, {});
      mod = res.instance;
    } else {
      const wasmPath = wasmSource || path.join(__dirname, "bloodread_lib.wasm");
      const bytes = fs.readFileSync(wasmPath);
      const res = await WebAssembly.instantiate(bytes, {});
      mod = res.instance;
    }
    const runner = createRunner(mod.exports);
    cachedExports = runner;
    return runner;
  })();

  if (!wasmSource) cachedInitPromise = loader;
  return loader;
}

function getDefaultRunner() {
  if (!cachedExports) {
    throw new Error("bloodread Wasm not initialized. Call `await init(wasmPath)` first.");
  }
  return cachedExports;
}

module.exports = {
  init,
  createRunner,
  parseMarkdown: (data, filename) => getDefaultRunner().parseMarkdown(data, filename),
  parseJson: (data, filename) => getDefaultRunner().parseJson(data, filename),
  parseJsonRaw: (data, filename) => getDefaultRunner().parseJsonRaw(data, filename),
  parseFileMarkdown: (filePath) => getDefaultRunner().parseFileMarkdown(filePath),
  parseFileJson: (filePath) => getDefaultRunner().parseFileJson(filePath),
};
