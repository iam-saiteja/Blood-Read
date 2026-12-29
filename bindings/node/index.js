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

  return {
    parseMarkdown(data, filename) {
      return invoke(data, filename, false);
    },
    parseJson(data, filename) {
      return JSON.parse(invoke(data, filename, true));
    },
    parseJsonRaw(data, filename) {
      return invoke(data, filename, true);
    },
    parseFileMarkdown(filePath) {
      const buf = fs.readFileSync(filePath);
      return invoke(buf, path.basename(filePath), false);
    },
    parseFileJson(filePath) {
      const buf = fs.readFileSync(filePath);
      return JSON.parse(invoke(buf, path.basename(filePath), true));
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
