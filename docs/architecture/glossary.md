---
title: Glossary — technical terms and tools
summary: Short definitions of the technical terms, tools and services used in the architecture docs.
layer: architecture
components: []
tags: [glossary]
related:
  - meta/glossary.md
---

# Glossary — technical terms and tools

Documentation terms (ADR, layer, status…) are in [meta/glossary.md](../meta/glossary.md).

- **Audit event**: a notice that Python sends to audit hooks when code does something of interest, such as starting a process ([PWB-0002](decisions/PWB-0002-audit-hook-for-subprocesses.md)).
- **Caddy**: a web server and reverse proxy that serves the built docs site locally as `docs-serve` ([dev-environment.md](dev-environment.md)).
- **CI**: Continuous Integration, the automatic checks and builds on every push to `main` and every pull request ([quality-gate.md](quality-gate.md#ci-after-push)).
- **Docker Compose**: the tool that defines and runs multi-container setups from `compose.yaml`, and the single entry point for running the project on a developer's machine ([dev-environment.md](dev-environment.md)).
- **`docspecsite`**: the docs tool that checks, lists and renders docs with per-doc history, kept in its own repo and pinned to a version here ([docs-tooling.md](docs-tooling.md)).
- **Hatchling**: the build backend that turns the repo into an installable package ([PWB-0003](decisions/PWB-0003-hatchling-with-hatch-vcs.md)).
- **`mdformat`**: a Markdown formatter (Python) that normalizes formatting without re-wrapping lines ([quality-gate.md](quality-gate.md#prek-on-commit)).
- **`prek`**: a fast drop-in replacement for `pre-commit` that runs checks as Git commit hooks ([quality-gate.md](quality-gate.md#prek-on-commit)).
- **SemVer**: semantic versioning, with versions `MAJOR.MINOR.PATCH` whose parts mean what [versioning.md](versioning.md#what-each-part-means) says.
- **`sys.monitoring`**: the interface of Python through which a tool gets events of running code, such as a function's start ([PWB-0001](decisions/PWB-0001-sys-monitoring-for-function-calls.md)).
- **Tool id**: the number under which one tool uses `sys.monitoring` ([counting.md](counting.md#the-shared-tool-id)).
- **Trusted publishing**: uploads to PyPI that a named workflow makes without a stored token ([reference/external/pypi.md](../reference/external/pypi.md#trusted-publishing)).
