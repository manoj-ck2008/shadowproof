# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `2.0.x` | Yes |
| `1.1.x` | Security fixes only |

## Reporting a Vulnerability

Please do not open a public GitHub issue for security vulnerabilities involving path traversal, arbitrary file read/write, zip-slip, image bomb DoS, or cryptographic signature bypass. Report privately via [GitHub Private Vulnerability Reporting](https://github.com/manoj-ck2008/shadowproof/security/advisories/new) or email `manojchowdary.kari@gmail.com` with reproduction steps and impact scope.

## Built-in Hardening Defaults

- Path traversal canonical validation on all case, evidence, and verification routes.
- ZIP archive import byte/count limits and normalized relative path checks.
- Pillow decompression limit (`Image.MAX_IMAGE_PIXELS = 50_000_000`).
- Optional bearer API key enforcement (`SHADOWPROOF_API_KEY`).
- Zero-telemetry offline mode (`OFFLINE_MODE=true`) and EXIF stripping before remote VLM inference.
