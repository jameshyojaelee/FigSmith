# Security Policy

## Supported Versions

Security fixes are provided for the latest minor release line of FigSmith.

| Version | Supported |
| :--- | :--- |
| `0.1.x` (latest) | Yes |

## Reporting a Vulnerability

Please report suspected security vulnerabilities privately rather than opening a public GitHub issue.

1. **Preferred channel:** Submit a private report through GitHub Security Advisories at:
   `https://github.com/jameshyojaelee/FigSmith/security/advisories/new`
2. **Direct maintainer contact:** If you cannot use GitHub Security Advisories, contact the repository maintainer via the GitHub profile `https://github.com/jameshyojaelee` with the subject prefix `[FigSmith Security]`.

Please include:
- A clear description of the vulnerability and its potential impact.
- Minimal steps to reproduce (or a sanitized proof-of-concept SVG/PNG/handoff file and command).
- Affected FigSmith version, operating system, and build/installer type.

## Scope

In-scope components include:
- Desktop Tauri host security boundaries (IPC permissions, OSI Vault confinement, loopback push bridge, and update verification).
- Core Rust SVG/PNG/JPEG/PDF/TIFF/EPS/PPTX parsers, firewalls (`figsmith-svg`), canonical OSI handoff ingestion (`osi-handoff-v2`), and PDF/raster export engines (`figsmith-pdf`, `figsmith-export`).
- Local MCP server (`figsmith-cli`) and WebAssembly core (`figsmith-wasm`).

Out of scope:
- Issues originating solely in user-configured external AI providers or third-party APIs.
- Attacks requiring prior local code execution or compromise of the host operating system outside FigSmith's security boundary.

## Response Targets

- **Acknowledgment:** Within 72 hours of receiving a report.
- **Initial triage and severity assessment:** Within 7 days.
- **Remediation and coordinated disclosure:** Target 30 to 90 days depending on severity and complexity.
