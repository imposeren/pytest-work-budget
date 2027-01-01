---
title: "PWB-0001: sys.monitoring counts function calls"
summary: Calls of a Python function are counted with Python's own monitoring events, not by replacing the function.
layer: architecture
status: implemented
milestone: first-release
priority: must
decision: accepted
date: 2026-12-31
components: [counters]
tags: [adr, python, monitoring]
related:
  - architecture/counting.md
  - architecture/public-interface.md
---

# PWB-0001: sys.monitoring counts function calls

## Context

A test counts how many times one Python function of the code under test runs.
The count must not depend on how a caller got hold of the function, and counting must not change the code under test.
It must also work while a coverage tool runs, because the tests of many projects run with one.

## Options considered

1. **`sys.monitoring`** — the interface of the standard library through which tools get events of running code.
   - The event for a function's start can be switched on for one function alone, so other code runs at full speed ([its docs at 3.14.0](https://github.com/python/cpython/blob/v3.14.0/Doc/library/sys.monitoring.rst), read on 2026-12-31).
   - It watches the function itself, so a function imported by name elsewhere is counted.
   - It exists from Python 3.12 on.
   - Functions written in C have no such event.
2. **Replace the function with a counting copy** — what a test does by hand with a patch.
   - It works on every version of Python.
   - It takes 5 to 10 lines per test.
   - It misses calls when the function is imported by name elsewhere.
   - It changes the code under test.

## Decision

Option 1, `sys.monitoring`.
It counts every call of the function and leaves the code under test as it is.

## Consequences

- Python 3.12 is the lowest supported version.
- `CallsOf` refuses functions written in C.
- The event names the code that starts and not the function object, so functions that share their code are counted together.
- Counting works under `pytest-cov`, because the counter uses an id that Python reserves for no kind of tool: [The shared tool id](../counting.md#the-shared-tool-id).
