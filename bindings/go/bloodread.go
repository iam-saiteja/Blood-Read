// Package bloodread provides a thin, CGo-free Go wrapper around the native
// `bloodread` CLI binary (PDF, DOCX, XLSX, PPTX, EPUB, HTML, CSV, TSV ->
// Markdown & JSON AST).
package bloodread

import (
	"bytes"
	"context"
	"fmt"
	"os"
	"os/exec"
	"strings"
)

// ResolveBinary returns explicit if non-empty, else $BLOODREAD_BIN, else "bloodread".
func ResolveBinary(explicit string) string {
	if explicit != "" {
		return explicit
	}
	if v := os.Getenv("BLOODREAD_BIN"); v != "" {
		return v
	}
	return "bloodread"
}

func run(ctx context.Context, binary string, args ...string) (string, error) {
	exe := ResolveBinary(binary)
	cmd := exec.CommandContext(ctx, exe, args...)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Run(); err != nil {
		msg := strings.TrimSpace(stderr.String())
		if msg == "" {
			return "", fmt.Errorf("bloodread (%s): %w", exe, err)
		}
		return "", fmt.Errorf("bloodread (%s): %w: %s", exe, err, msg)
	}
	return stdout.String(), nil
}

// ReadMarkdown parses path into Markdown using $BLOODREAD_BIN or PATH.
func ReadMarkdown(ctx context.Context, path string) (string, error) {
	return run(ctx, "", path)
}

// ReadJSON parses path into canonical JSON AST text using $BLOODREAD_BIN or PATH.
func ReadJSON(ctx context.Context, path string) (string, error) {
	return run(ctx, "", "--json", path)
}

// ReadMarkdownWith parses path using an explicit bloodread binary path.
func ReadMarkdownWith(ctx context.Context, binary, path string) (string, error) {
	return run(ctx, binary, path)
}

// ReadJSONWith parses path to JSON AST using an explicit bloodread binary path.
func ReadJSONWith(ctx context.Context, binary, path string) (string, error) {
	return run(ctx, binary, "--json", path)
}
