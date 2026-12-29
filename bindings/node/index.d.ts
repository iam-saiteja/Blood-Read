export type BlockKind =
  | "heading"
  | "paragraph"
  | "list_item"
  | "table"
  | "code"
  | "quote"
  | "raw_fallback";

export interface Block {
  kind: BlockKind;
  level: number;
  text?: string;
  rows?: string[][];
  html?: string;
}

export interface Page {
  index: number;
  confidence: number;
  flags: string[];
  blocks: Block[];
}

export interface DocumentAST {
  source: string;
  format: string;
  page_count: number;
  pages: Page[];
}

export interface BloodReadRunner {
  parseMarkdown(data: Uint8Array | ArrayBuffer, filename: string): string;
  parseJson(data: Uint8Array | ArrayBuffer, filename: string): DocumentAST;
  parseJsonRaw(data: Uint8Array | ArrayBuffer, filename: string): string;
  parseFileMarkdown(filePath: string): string;
  parseFileJson(filePath: string): DocumentAST;
}

export function init(
  wasmSource?: string | Uint8Array | ArrayBuffer | WebAssembly.Module
): Promise<BloodReadRunner>;
export function createRunner(exports: WebAssembly.Exports): BloodReadRunner;
export function parseMarkdown(data: Uint8Array | ArrayBuffer, filename: string): string;
export function parseJson(data: Uint8Array | ArrayBuffer, filename: string): DocumentAST;
export function parseJsonRaw(data: Uint8Array | ArrayBuffer, filename: string): string;
export function parseFileMarkdown(filePath: string): string;
export function parseFileJson(filePath: string): DocumentAST;
