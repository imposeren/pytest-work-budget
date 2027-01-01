---
title: "PWB-0004: pytest as the test framework, used as a library"
summary: "How the package ties into `pytest`: it uses `pytest` as a library and is no plugin."
layer: architecture
status: implemented
milestone: first-release
priority: must
decision: accepted
date: 2026-12-31
components: [budgets, growth-tests, dev-environment]
tags: [adr, testing, python]
related:
  - architecture/counting.md
  - architecture/public-interface.md
  - architecture/quality-gate.md
---

# PWB-0004: pytest as the test framework, used as a library

## Context

The package is made for tests that run with `pytest`.
It has to say how it ties into `pytest`, and which versions it supports.
Its own tests also need a framework, and have to show how a failure looks in a real `pytest` report.

Two criteria decide how the package ties into `pytest`:

- One test can hold several budgets.
- An allowed count can be worked out in the test.

Both come before doing without a wrapper around the test.

## Options considered

1. **`pytest` as a library** — tests import the public names, and the package calls `pytest.fail` and relies on the way `pytest` reads a signature.
   - Nothing is active in a project's tests until a test uses it.
   - It works with plain `pytest`, `pytest-xdist`, `pytest-asyncio` and the `pytest` plugin of AnyIO.
   - One test can hold several budgets, with allowed counts that the test worked out.
   - It needs a wrapper around a decorated test.
2. **A registered `pytest` plugin** — an entry point that brings a `work` fixture, a marker for the limits, and hooks.
   - It needs no wrapper around the test.
   - It allows only one budget per test, with limits fixed in the marker.

## Decision

Option 1, `pytest` as a library.
The registered plugin lost because its marker allows one budget per test, with limits fixed in the marker.
The package registers no entry point, because it has no hook, fixture or option.

It supports `pytest` 8.4 and newer.
8.4.0 is the first release whose metadata on [PyPI](https://pypi.org/project/pytest/8.4.0/) names Python 3.14, the newest supported version of Python (checked on 2026-12-31).

The package's own tests use `pytest` too.

## Consequences

- `pytest` is the only package that is installed with this one.
- The package's tests run sample tests through `pytest`'s fixture `pytester` and compare whole failure messages.
  The subprocess counter is tested with real processes.
- The tests run on [each tested version of `pytest`](../public-interface.md#supported-versions-and-platform), with warnings as errors.
- The development dependencies `pytest-asyncio`, `anyio`, `pytest-cov` and `pytest-xdist` are there to test that the package works with each of them.
- The line with the size of a growth test relies on two attributes of `pytest`'s failure exception ([counting.md](../counting.md#the-line-with-the-size)), so a new major version of `pytest` can need a change there.
