---
title: Limit the work of a test
summary: How to write a work budget, choose its limits and see that it counts the right thing.
layer: guides
status: implemented
components: [budgets, counters]
tags: [guide, limits]
related:
  - architecture/counting.md
  - guides/check-how-work-grows.md
---

# Limit the work of a test

Use this guide when a test should fail as soon as the code does more work than it needs, such as one more `git` process per file.
At the end you have a test that fails with a count instead of a time, so it gives the same result on every machine.

## Before you start

- The package is installed in the project's test environment ([README](../../README.md#install)).
- You know which work is worth a limit.
  Good candidates are slow steps that the code repeats by mistake, such as starting a process or parsing a file.

## Steps

1. Put the code to measure into a `with work_budget(...)` block, and keep the setup of the test outside of it:

   ```python
   from pytest_work_budget import CallsOf, SubprocessRuns, work_budget


   def test_status_starts_one_git(repo: Path):
       write_files(repo, count=20)
       with work_budget(SubprocessRuns("git") <= 1, CallsOf(parse_status) <= 1):
           read_status(repo)
   ```

   - **`SubprocessRuns("git")`** counts the started processes of one program, and `SubprocessRuns()` those of all programs.
   - **`CallsOf(parse_status)`** counts the calls of one Python function, method or property.

   One failure reports every limit that is not met.

2. When nothing in the test needs to stay outside, use the decorator in place of the block:

   ```python
   @work_budget(SubprocessRuns() <= 0)
   def test_help_starts_no_process():
       show_help()
   ```

   It counts the body of the test without its fixtures.
   To count a fixture's work, use the block inside a fixture.

3. Choose the sign:

   - **`<=`** is the usual form.
     The test keeps passing when the code gets better.
     `counter < 9` works too and means `counter <= 8`.
   - **`==`** is for a count that must be exact, such as a file that is read once and not zero times.

4. Choose the allowed count:

   - **A number,** also one that the test works out, such as `SubprocessRuns("git") <= len(files)`.

   - **Another counter,** when one kind of work may follow another: `CallsOf(parse_page) <= CallsOf(read_page)`.
     It can be multiplied and added to: `SubprocessRuns("git") <= 2 * CallsOf(read_page) + 3`.

     Such a limit compares totals and not pairs, and more work on its right side allows more on its left.
     Where that matters, give the right side a limit of its own in the same budget.

## Check that it worked

See the new budget fail once: lower its allowed count until the test fails, and compare the count in the message with what you expect.

```text
git subprocess runs: counted 1, the budget allows at most 0.
```

Without this step, a budget that counts nothing looks like one that passes.
A misspelled program name counts 0, and 0 passes every limit with `<=`.

## If something goes wrong

- **The count of processes is 0, but the work happens.**
  With `shell=True`, the process that counts is the shell.
  Processes that are not started through Python's `subprocess` module are not counted at all.
- **The count of calls is lower than expected.**
  A cache in front of the function answered the other calls.
- **The count of calls is higher than expected.**
  Functions that share their code are counted together, such as those made by one factory function.

`help(SubprocessRuns)` and `help(CallsOf)` say exactly what each of them counts.
