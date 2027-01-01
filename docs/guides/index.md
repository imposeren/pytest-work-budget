---
title: Guides
summary: Step-by-step procedures for common development and operations tasks on the project.
layer: guides
status: [implemented, specified]
components: []
tags: [overview, guides]
related:
  - architecture/index.md
  - agents/index.md
---

# Guides

How to do things on this project, step by step: the **current** procedure for each recurring task.
Guides say *how to*, and the [architecture](../architecture/index.md) docs they link to say *why it is built that way*.
What belongs here is in [meta/layers.md](../meta/layers.md#guides), and a new guide starts from [meta/templates/guide-doc.md](../meta/templates/guide-doc.md).

## Docs in this folder

- [Limit the work of a test](limit-the-work-of-a-test.md) — How to write a work budget, choose its limits and see that it counts the right thing.
- [Check how work grows](check-how-work-grows.md) — How to write a growth test, which runs the same code with inputs of different sizes.
- [Write your own counter](write-your-own-counter.md) — How to count another kind of work, such as SQL queries.
- [Set up your machine to contribute](contributor-setup.md) — One-time machine setup: host tools, commit hooks and daily use.

### Releases

> **Not built yet.**
> **Milestone:** `pypi-release`, `must`

- [Release a version](release-a-version.md) — How to publish a new version on PyPI, and what to do when that fails.
