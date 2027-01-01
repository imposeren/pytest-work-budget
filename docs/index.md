---
title: "pytest-work-budget documentation"
summary: Entry point to all documentation layers — what each layer is for and where to start reading.
layer: root
status: implemented
components: []
tags: [overview, navigation]
related:
  - meta/index.md
  - agents/index.md
---

# pytest-work-budget documentation

A Python package for `pytest` tests that limits how much work code does, by counting calls and subprocesses instead of measuring time.

These docs are the **finished specification** of the system — they describe what the system is and does, not a history of changes.
Where docs and code disagree, the docs say what the code should become (see [lifecycle](meta/lifecycle.md)).

## Docs in this folder

Documentation is organized in parallel **layers**.
Each one describes the same system from a different angle, and each has its own overview (`index.md`) with deeper docs below it.

- [Documentation method](meta/index.md) — How documentation itself works: structure, front matter, linking and versioning.
- [Architecture](architecture/index.md) — Technical design, infrastructure, and recorded decisions ([ADRs](meta/glossary.md#adr) — architecture decision records).
- [Guides](guides/index.md) — Step-by-step procedures: how to do common development and operations tasks.
- [Usage by Agents](agents/index.md) — How AI agents work in this project, and how Claude Code is set up.
- [Reference](reference/index.md) — Precise lookup information: generated code and HTTP API reference, and hand-written facts about external platforms.
- [Roadmap](roadmap.md) — The project's milestones in order, each with its goal.

## Where the rules are

The people who use this package are developers, so it has none of the documentation method's layers `behavior`, `scenarios` and `ui`.
Their content has these places instead, and each fact is written out in only one of them:

- **How to use the package:** the [guides](guides/index.md).
- **What exactly a public name accepts, does and refuses:** its docstring.
- **How it works inside, and why:** [architecture](architecture/index.md).

A new feature starts with its guide and the signatures and docstrings of its public names, and its code follows them.
Where a doc of the method speaks of behavior, scenario or UI docs, this section holds instead.

## Where to start

- **New to the project (any role):** read the [README](../README.md), then the [guides](guides/index.md).
- **Developer:** [architecture/](architecture/index.md), then [architecture/dev-environment.md](architecture/dev-environment.md).
- **Doing a specific task (setup, migration, release…):** [guides/](guides/index.md).
- **Writing or changing docs:** [meta/](meta/index.md).
- **Unfamiliar term?**
  See the glossaries: [docs](meta/glossary.md) and [technical](architecture/glossary.md).
- **AI agent:** start at [agents/](agents/index.md), and read only as deep as your task needs.
