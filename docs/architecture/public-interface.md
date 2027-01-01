---
title: The public interface
summary: What the projects that use the package can rely on, and how the package is laid out and delivered.
layer: architecture
status: [implemented, changed]
milestone: first-release
priority: must
components: [budgets, growth-tests, counters, deploy]
tags: [public-interface, packaging, compatibility]
code:
  - pytest_work_budget
related:
  - architecture/counting.md
  - architecture/versioning.md
  - architecture/decisions/PWB-0001-sys-monitoring-for-function-calls.md
  - architecture/decisions/PWB-0002-audit-hook-for-subprocesses.md
  - architecture/decisions/PWB-0003-hatchling-with-hatch-vcs.md
  - architecture/decisions/PWB-0004-pytest-as-the-test-framework.md
  - architecture/decisions/PWB-0005-publish-to-pypi-from-a-tag.md
---

# The public interface

The one public module is `pytest_work_budget`, and a test imports the names it needs from there.
Everything else is in `pytest_work_budget/_internal/`, is private and may change in any release.

## Interfaces

### What a major version protects

[versioning.md](versioning.md#what-each-part-means) says what each part of a version number means.
The public interface that it speaks of is this:

- The names in `__all__` of `pytest_work_budget` and their arguments, as their docstrings describe them.
  Members that only the package itself calls, such as `Tally.close`, are not protected.
- The meaning of limits and growth rules.

The wording of messages is not protected, so tests should not compare it.

## Building blocks

### The built package

> **Changed, not built yet.** The package is not on PyPI yet, and installs from the repo's Git URL at a release tag.
> **Milestone:** `pypi-release`

- Hatchling builds it, with the version from the Git tag ([PWB-0003](decisions/PWB-0003-hatchling-with-hatch-vcs.md)).
- The source distribution holds `src`, the README, the license and the files that Hatchling adds, such as `pyproject.toml`.
- It carries types (`py.typed`).
- It is on PyPI, the public index of Python packages, and installs by its name, `pytest-work-budget` ([PWB-0005](decisions/PWB-0005-publish-to-pypi-from-a-tag.md)).

## Settings and limits

### Supported versions and platform

- **Python 3.12 or newer,** because `sys.monitoring` starts in 3.12.
  The tests run on 3.12 and 3.14.
- **`pytest` 8.4 or newer** ([PWB-0004](decisions/PWB-0004-pytest-as-the-test-framework.md)).
  The tests run on 8.4 and on the newest `pytest`.
- **Linux only.**
  On Windows, the audit event for a started process names no executable unless the caller passes one.
  So `SubprocessRuns("git")` would count nothing there, and a limit of `<= 0` would pass (read in the source of CPython 3.14, not tried).
  macOS is not tried.

## Ways not taken

- **Functions that make a counter,** such as `calls_of(...)`.
  A project's own counter is a class, so all counters read alike.
- **`CallsOf` with a class and a name as text.**
  A type checker and a rename follow the function itself.
