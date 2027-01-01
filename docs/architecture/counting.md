---
title: Counting and judging
summary: How counters run while a block is open, and how budgets and growth tests judge the counts.
layer: architecture
status: implemented
milestone: first-release
priority: must
components: [budgets, growth-tests, counters]
tags: [counters, concurrency, monitoring]
code:
  - pytest_work_budget
related:
  - guides/limit-the-work-of-a-test.md
  - guides/check-how-work-grows.md
  - guides/write-your-own-counter.md
  - architecture/public-interface.md
  - architecture/decisions/PWB-0001-sys-monitoring-for-function-calls.md
  - architecture/decisions/PWB-0002-audit-hook-for-subprocesses.md
  - architecture/decisions/PWB-0004-pytest-as-the-test-framework.md
---

# Counting and judging

A counting block runs counters while a part of a test runs, and gives each of them a tally to fill.
What opened the block judges the counts afterwards: `work_budget` by its limits, and `work_growth` by its growth rules.

```mermaid
flowchart LR
    B["work_budget"] -- opens --> CB["counting block"]
    G["work_growth"] -- "runs the test per size" --> M["measured_work"]
    M -- opens --> CB
    CB -- "starts and stops" --> C["counters"]
    C -- "add to" --> T["tallies"]
    S["SubprocessRuns"] -. "is a" .-> C
    F["CallsOf"] -. "is a" .-> C
```

This doc says how the parts work inside.
What a test author can rely on is in the docstrings of the public names, and how to use them is in the [guides](../guides/index.md).

## Building blocks

### Counters, tallies and limits

- **`WorkCounter`** is the only thing that budgets and growth tests know about a counter.
  A new kind of work is one more subclass, in this package or in a project.
- **`Tally`** holds the count of one counter in one block.
  Counters hold no count, so one counter object can serve many blocks.
- **`WorkLimit`** is what `<=`, `<` and `==` return in place of a `bool`, similar to the columns of SQLAlchemy.
  It raises when it is used as a yes-or-no value, or `assert counter <= 8` would always pass.

### The counting block

- Counters start in the order given and stop in reverse order.
- Every counter that started is stopped, also when another one raises.
- A counter is closed the same way as after a normal end, also when an exception leaves the block.
  So its count is complete, and it cannot swallow the exception.
- Counting is process-wide: the work of every thread and async task counts, because the sources of events do not say who opened the block.
- Blocks are independent.
  Each has tallies of its own, so nested blocks both count the same work.

### The test wrapper

`work_budget` and `work_growth` share the wrapper that takes the place of a decorated test.

- It keeps what `pytest` reads from the test: name, module, attributes and signature.
- It leaves the arguments that the decorator supplies out of the signature, or `pytest` would look for fixtures with these names.
- For an `async def` test it is an `async def` function, so the block stays open until the body has ended.
- It refuses what would pass without checking anything: a class, a generator function, and a sync test that returns something to await.

### `work_budget`

One budget object must not be entered from several threads or async tasks at the same time.
Leaving it closes the block that was opened last, which can then be another thread's.
Supporting that is not worth the code, because each thread or task can write a `work_budget(...)` of its own.

### `SubprocessRuns`

`SubprocessRuns` listens to Python's audit event `subprocess.Popen` ([PWB-0002](decisions/PWB-0002-audit-hook-for-subprocesses.md)).
Python sends the event before it creates the process, so an attempt that fails counts too.

An audit hook cannot be removed.
So all these counters share one hook, which is added when the first of them starts and does nothing while none runs.

### `CallsOf`

`CallsOf` unwraps its target down to the innermost Python function and counts the starts of that function's code with `sys.monitoring` ([PWB-0001](decisions/PWB-0001-sys-monitoring-for-function-calls.md)).
The event is switched on for that code only, so other code runs at full speed.

#### The shared tool ID

`sys.monitoring` tells its users apart by a number, the tool ID.
All running `CallsOf` counters share one.

- It is 3, or 4 when 3 is taken.
  Python has the IDs 0 to 5, and names 0, 1, 2 and 5 for debuggers, coverage tools, profilers and optimizers.
- There is no setting for it, because a tool that holds 3 only moves the counter to 4.
  When both are taken, the error names the tools that hold them.
- It is taken when the first counter starts and freed when the last one stops.
- Taking it calls `sys.monitoring.restart_events()`.
  Without it, the counter could miss calls without a sign.

### `work_growth`

For each size in order, `work_growth` calls the test with the size and a new `measured_work` object.
After the last size, it judges each counter: first it checks whether the count is 0 at every size, then it applies the counter's growth rule.

#### The line with the size

When the test raises, fails or skips at one size, the wrapper adds a line that names the size to the exception.
It is a note on the exception, except for a failure without a traceback, where `pytest` prints no notes.
There the wrapper appends the line to the failure's message.
This relies on the attributes `msg` and `pytrace` of `pytest`'s failure exception (tried on `pytest` 8.4.0 and 9.2.0 on 2026-12-31).

## Ways not taken

- **`contextlib.ContextDecorator` for the decorator form.**
  It closes the block before an async body runs (tried on Python 3.12 and 3.14).
- **A budget that supplies a `measured_work` argument,** as `work_growth` does.
  A test could then hold only one budget, and could forget to enter it.
- **One `pytest` test per size.**
  It would give each size fresh fixtures.
  It needs state shared between tests, which `pytest-xdist` splits over processes.
- **A `proportional` rule that compares neighboring sizes.**
  It catches growth that a large fixed part hides.
  It needs three sizes, and fails more often for work done in batches.
