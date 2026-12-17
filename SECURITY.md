# Security & Privacy Policy

## Local-Only Execution Guarantee

`vis-sov-audit` executes **100% locally** on your machine. It makes **zero outbound network requests** and never uploads videos, frames, helper data, feature tensors, or generated HTML reports.

## Synthetic Sample Guarantee

All files under `samples/` are procedurally synthesized via `samples/generate_samples.py` (2D geometric vectors and synthetic random arrays). They contain **zero real human portraits**, **zero personal data**, and **zero third-party copyrighted media**.

## Scope Boundary

This open-source repository contains **audit and red-team detection probes only**. It intentionally excludes proprietary remediation engines, codec rewriters, oblique erasure models, and zero-knowledge provers.

## Reporting a Vulnerability

If you discover a security bug in the CLI, parsers, or HTML report escaping, please open a private security advisory or contact the maintainers directly before public disclosure.
