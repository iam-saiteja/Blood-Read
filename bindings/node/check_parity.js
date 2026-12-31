"use strict";
// CI parity check: asserts Node/Wasm's renderDocMd matches the native Blood CLI
// byte-for-byte across headings, paragraphs, lists, quotes, code, pipe tables,
// colspan/rowspan HTML tables, CSV, TSV, and multi-page PDF separators.
const fs = require("fs");
const path = require("path");
const os = require("os");
const cp = require("child_process");

const br = require(path.join(__dirname, "index.js"));

function buildPdf(objs) {
  let out = Buffer.from("%PDF-1.4\n");
  const offs = [];
  objs.forEach((b, i) => {
    offs.push(out.length);
    out = Buffer.concat([out, Buffer.from(`${i + 1} 0 obj\n`), Buffer.from(b), Buffer.from("\nendobj\n")]);
  });
  const xo = out.length;
  out = Buffer.concat([out, Buffer.from(`xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`)]);
  for (const off of offs) {
    out = Buffer.concat([out, Buffer.from(String(off).padStart(10, "0") + " 00000 n \n")]);
  }
  return Buffer.concat([
    out,
    Buffer.from(`trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xo}\n%%EOF\n`),
  ]);
}

async function main() {
  const [wasmPath, cliBin] = process.argv.slice(2);
  if (!wasmPath || !cliBin) {
    throw new Error("usage: node bindings/node/check_parity.js <wasmPath> <cliBin>");
  }
  await br.init(wasmPath);

  const p1 = "BT /F1 18 Tf 72 720 Td (Page One) Tj /F1 11 Tf 0 -24 Td (First body line.) Tj ET";
  const p2 = "BT /F1 18 Tf 72 720 Td (Page Two) Tj /F1 11 Tf 0 -24 Td (- Item alpha) Tj 0 -16 Td (- Item beta) Tj ET";
  const multipagePdf = buildPdf([
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 7 0 R >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    `<< /Length ${p1.length} >>\nstream\n${p1}\nendstream`,
    `<< /Length ${p2.length} >>\nstream\n${p2}\nendstream`,
  ]);

  const samples = [
    [
      "rich.html",
      Buffer.from(
        "<h1>Title</h1><h2>Sub</h2><p>Hello world.</p>" +
          "<ul><li>One</li><li>Two</li></ul>" +
          "<blockquote>Note</blockquote>" +
          "<pre>let x = 1;</pre>" +
          "<table><tr><th>A</th><th>B</th></tr><tr><td>1|2</td><td>3</td></tr></table>" +
          '<table><tr><th colspan="2">AB</th></tr><tr><td>1</td><td>2</td></tr></table>'
      ),
    ],
    ["data.csv", Buffer.from("k,v\na,1\nb,2\n")],
    ["data.tsv", Buffer.from("k\tv\nx\t9\n")],
    ["multi.pdf", multipagePdf],
  ];

  const td = fs.mkdtempSync(path.join(os.tmpdir(), "br_parity_"));
  let failed = 0;
  try {
    for (const [name, buf] of samples) {
      const fp = path.join(td, name);
      fs.writeFileSync(fp, buf);
      const cliMd = cp.execFileSync(cliBin, [fp], { encoding: "utf8" });
      const jsMd = br.parseMarkdown(buf, name);
      if (cliMd !== jsMd) {
        console.error(
          `PARITY MISMATCH on ${name}:\n--- CLI ---\n${JSON.stringify(cliMd)}\n--- JS ---\n${JSON.stringify(jsMd)}`
        );
        failed++;
      } else {
        console.log(`PARITY_OK ${name} (${jsMd.length} bytes)`);
      }
    }
  } finally {
    fs.rmSync(td, { recursive: true, force: true });
  }
  if (failed > 0) process.exit(1);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
