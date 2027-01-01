---
title: "PWB-0002: An audit hook counts started subprocesses"
summary: Started subprocesses are counted through Python's audit event for them, not by replacing the functions that start them.
layer: architecture
status: implemented
milestone: first-release
priority: must
decision: accepted
date: 2026-12-31
components: [counters]
tags: [adr, python, subprocess]
related:
  - architecture/counting.md
  - architecture/public-interface.md
---

# PWB-0002: An audit hook counts started subprocesses

## Context

A test counts how many processes the code under test starts, all of them or those of one program.
Code starts a process through several functions of the `subprocess` module and of `asyncio`.
Counting must not replace any function, as [the package's strategy](../index.md#solution-strategy) says.

## Options considered

1. **An audit hook** — a function that Python calls for each of its audit events, added with `sys.addaudithook`.
   - Python raises the event `subprocess.Popen` for every process that the `subprocess` module starts ([the docs of `subprocess` at 3.14.0](https://github.com/python/cpython/blob/v3.14.0/Doc/library/subprocess.rst), read on 2026-12-31).
   - `asyncio` with its own event loops starts its processes through that module ([its source at 3.14.0](https://github.com/python/cpython/blob/v3.14.0/Lib/asyncio/unix_events.py), read on 2026-12-31).
   - The event has the executable among its arguments, so one program can be told from another.
   - A hook cannot be removed: Python offers no call for it ([the docs of `sys` at 3.14.0](https://github.com/python/cpython/blob/v3.14.0/Doc/library/sys.rst), read on 2026-12-31).
2. **Replace `subprocess.Popen` with a counting copy** — it can be undone after each test.
   It changes what the code under test runs, which the package never does.

## Decision

Option 1, an audit hook on the event `subprocess.Popen`.
It sees every start in one place and leaves the code under test as it is.

## Consequences

- One hook stays in the process for good once a counter has run, so it must cost next to nothing when no counter runs ([counting.md](../counting.md#subprocessruns)).
- An attempt to start a process that fails counts too ([`SubprocessRuns`](../counting.md#subprocessruns)).
- Processes that are started without the `subprocess` module are not counted.
- What the event reports on Windows is one reason why [Linux is the only supported platform](../public-interface.md#supported-versions-and-platform).
