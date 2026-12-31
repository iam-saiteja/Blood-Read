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

func hasFatalWarning(stderr string) bool {
	return strings.Contains(stderr, "warning: encrypted PDF") ||
		strings.Contains(stderr, "warning: unsupported PDF stream filter")
}

func run(ctx context.Context, binary string, strict bool, args ...string) (string, error) {
	exe := ResolveBinary(binary)
	cmd := exec.CommandContext(ctx, exe, args...)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Run(); err != nil {
		errMsg := strings.TrimSpace(stderr.String())
		if errMsg == "" {
			return "", fmt.Errorf("bloodread (%s): %w", exe, err)
		}
		return "", fmt.Errorf("bloodread (%s): %w: %s", exe, err, errMsg)
	}
	errMsg := strings.TrimSpace(stderr.String())
	if errMsg != "" {
		if strict && hasFatalWarning(errMsg) {
			return "", fmt.Errorf("bloodread (%s): %s", exe, errMsg)
		}
		fmt.Fprintln(os.Stderr, errMsg)
	}
	return stdout.String(), nil
}

// ReadMarkdown parses path into Markdown using $BLOODREAD_BIN or PATH.
// Returns an error for encrypted or unsupported_filter PDFs instead of silently returning "".
func ReadMarkdown(ctx context.Context, path string) (string, error) {
	return run(ctx, "", true, path)
}

// ReadJSON parses path into canonical JSON AST text using $BLOODREAD_BIN or PATH.
func ReadJSON(ctx context.Context, path string) (string, error) {
	return run(ctx, "", false, "--json", path)
}

// ReadMarkdownWith parses path using an explicit bloodread binary path.
func ReadMarkdownWith(ctx context.Context, binary, path string) (string, error) {
	return run(ctx, binary, true, path)
}

// ReadJSONWith parses path to JSON AST using an explicit bloodread binary path.
func ReadJSONWith(ctx context.Context, binary, path string) (string, error) {
	return run(ctx, binary, false, "--json", path)
}
