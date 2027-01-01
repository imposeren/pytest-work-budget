---
title: Write your own counter
summary: How to count another kind of work, such as SQL queries, so that budgets and growth tests can limit it.
layer: guides
status: implemented
components: [counters]
tags: [guide, counters]
related:
  - architecture/counting.md
  - guides/limit-the-work-of-a-test.md
  - guides/check-how-work-grows.md
---

# Write your own counter

Use this guide when the work to limit is neither a started process nor a call of one Python function.
Database queries, HTTP requests and written files are typical cases.
At the end you have a counter that works in `work_budget` and `work_growth` like the built-in ones.

## Before you start

- You can write a work budget ([Limit the work of a test](limit-the-work-of-a-test.md)).
- You know how the library that does the work reports it, for example with a callback, an event or a list of what it did.
  When one Python function does all the work, `CallsOf` with that function is enough.

## Steps

1. Write a subclass of `WorkCounter` with a `label` and the method `counting`.
   This one counts the SQL statements of a `sqlite3` connection:

   ```python
   import sqlite3
   from collections.abc import Generator
   from contextlib import contextmanager

   from pytest_work_budget import Tally, WorkCounter, work_budget


   class SqlStatements(WorkCounter):
       label = "SQL statements"

       def __init__(self, connection: sqlite3.Connection) -> None:
           self.connection = connection

       @contextmanager
       def counting(self, tally: Tally) -> Generator[None]:
           self.connection.set_trace_callback(lambda statement: tally.add())
           yield
           self.connection.set_trace_callback(None)
   ```

   - **`label`** says what is counted, as a plural.
     Every failure line starts with it.
   - **`counting`** is open for as long as the budget's block is.
     It starts counting, waits at `yield` and stops counting.
     The code after `yield` also runs when the test fails, so it needs no `try`.
   - **`tally.add()`** adds one unit of work.
     When the library reports the work only at the end, call `tally.add(amount)` once after `yield`.

2. Use it like a built-in counter:

   ```python
   def test_all_names_come_from_one_query(connection: sqlite3.Connection):
       with work_budget(SqlStatements(connection) <= 1):
           read_names(connection)
   ```

3. Keep the count in the tally and never in the counter.
   One counter object can serve many blocks, and blocks can be open at the same time.

## Check that it worked

See a budget with the new counter fail once, with an allowed count that is too low:

```text
SQL statements: counted 3, the budget allows at most 1.
```

## If something goes wrong

- **`work_budget takes limits such as ..., but got False`.**
  The counter is a dataclass, whose own `==` replaces the one that makes limits.
  Write it with `@dataclass(eq=False)`.
- **The count is too low when two blocks with the same counter are open.**
  The library keeps only one callback, as `set_trace_callback` does, and the second block replaced the first one's.
  Use one block, or a hook of the library that takes several listeners.
