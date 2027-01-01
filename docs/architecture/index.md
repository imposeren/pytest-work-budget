---
title: Architecture
summary: Technical overview of the package — its solution strategy and the entry point to its technical design.
layer: architecture
status: implemented
components: []
tags: [overview, architecture]
related:
  - architecture/counting.md
  - architecture/public-interface.md
  - architecture/decisions/index.md
---

# Architecture

`pytest-work-budget` is a Python package that a project installs next to `pytest` and imports in its tests.
Its built-in counters count work with events that Python itself sends, and the package [judges the counts](counting.md) when a block or a test ends.
The other docs of this layer cover [the public interface](public-interface.md) and the machinery of this repo: docs, checks, development environment and releases.

## Solution strategy

- **Counting only observes.**
  The built-in counters get their counts from Python's own events, and the package never replaces a function of the code under test ([PWB-0001](decisions/PWB-0001-sys-monitoring-for-function-calls.md), [PWB-0002](decisions/PWB-0002-audit-hook-for-subprocesses.md)).
- **No clock.**
  No part of the package reads the time, so a test's result does not depend on the machine.
- **A small interface for counters.**
  Budgets and growth tests know a counter only through `WorkCounter`, and the built-in counters are its first implementations ([counting.md](counting.md#counters-tallies-and-limits)).
- **A library, and no `pytest` plugin.**
  Tests import what they use, and nothing hooks into `pytest` ([PWB-0004](decisions/PWB-0004-pytest-as-the-test-framework.md)).
- **Documentation first.**
  Docs are the spec, and code follows them ([meta/](../meta/index.md)).
- **Docker for the project's services and tools.**
  The docs tools, the tests and the project's own services run in containers defined in the repo ([dev-environment.md](dev-environment.md)).
  What runs on the host instead, such as the commit hooks, is in [dev-environment.md](dev-environment.md#host-requirements).
  CI, the automatic checks on GitHub, runs the tests outside the containers, against the built package ([PWB-0006](decisions/PWB-0006-github-actions-as-the-ci-system.md)).
- **Few dependencies in custom tooling.**
  Reach for an established library before writing code, and keep custom scripts small.

## Docs in this folder

- [Counting and judging](counting.md) — How counters run while a block is open, and how budgets and growth tests judge the counts.
- [The public interface](public-interface.md) — What the projects that use the package can rely on.
- [Docs tooling](docs-tooling.md) — How docs are checked, rendered with per-doc history, and served, by `docspecsite`.
- [Quality gate](quality-gate.md) — How every change is checked on its way into the project, by people, agents and automatic checks.
- [Ruff rules](ruff-rules.md) — The Ruff rules every Python file is checked against, and how the project adapts them.
- [Development environment](dev-environment.md) — Docker Compose as the single entry point, and what the host needs.
- [Versioning and releases](versioning.md) — How releases are versioned and published.
- [Architecture decision records](decisions/index.md) — Architecture decision records ([ADRs](../meta/glossary.md#adr)).
- [Components](components.md) — The list of components (front-matter values and path segments).
- [Review checklist](review-checklist.md) — draft: kinds of change that need a step no tool can detect, with what each requires.
- [Glossary — technical terms and tools](glossary.md) — Technical terms and tools.
