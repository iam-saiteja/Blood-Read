# Security Policy

## Supported Versions

Only the latest `0.4.x` release is supported with security updates.

## Reporting a Vulnerability

Please report security issues privately using GitHub's security advisory flow:

- Open a draft advisory at https://github.com/iam-saiteja/Blood-Read/security/advisories/new
- Include a minimal reproducer file (e.g. PDF, OOXML, EPUB, or HTML) and the `bloodread --version` output.

Do not open public issues for suspected crashes, parser denial-of-service vectors, or memory-safety bugs until a fix is released.

## Scope & Caveats

- `bloodread` runs offline on untrusted document inputs with bounded memory and recursion caps, and does not execute embedded scripts or macros.
- `bloodread` does not implement cryptography or TLS; encrypted PDFs and OOXML files are detected and flagged loudly rather than decrypted.
- Built with pre-alpha Blood (`0.0.26`).
