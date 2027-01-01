---
title: Check how work grows
summary: How to write a growth test, which runs the same code with inputs of different sizes and checks how the work grows.
layer: guides
status: implemented
components: [growth-tests, counters]
tags: [guide, growth]
related:
  - architecture/counting.md
  - guides/limit-the-work-of-a-test.md
---

# Check how work grows

Use this guide when the amount of work should not depend on the size of the input, or should grow no faster than the input.
A typical mistake that such a test finds is one query or one process per item, where one for all items is enough.
At the end you have a test that runs the same code with several sizes and compares the counts.

## Before you start

- You can write a work budget ([Limit the work of a test](limit-the-work-of-a-test.md)).
  When one fixed input is enough, a budget is the simpler test.

## Steps

1. Decorate the test with `@work_growth`, and take the arguments `measured_work` and `input_size`.
   The test runs once per size:

   ```python
   from pytest_work_budget import CallsOf, SubprocessRuns, work_growth


   @work_growth(
       input_sizes=[5, 10, 20],
       constant=[SubprocessRuns("git")],
       proportional=[CallsOf(parse_doc)],
   )
   def test_build_work_grows_with_docs(measured_work, input_size, tmp_path):
       root = tmp_path / str(input_size)
       write_docs(root, count=input_size)
       with measured_work:
           build(root)
   ```

   `work_growth` passes the two arguments to the test, and they need no fixtures:

   - **`input_size`** is the size of this run, one of `input_sizes`.
     The test decides what it means, here the number of docs.
   - **`measured_work`** counts the work done inside `with measured_work:`.
     Each run gets a new one.

2. Put only the code to measure into `with measured_work:`.
   The setup stays outside, because it grows with the size too.
   When setup is needed between two pieces of measured code, open `with measured_work:` twice, and the counts add up.

3. Give each size its own data.
   All sizes run in one test and share its fixtures, so `tmp_path` is the same folder for each of them.
   The example makes a folder per size.

   Clear every cache that outlives one size before `with measured_work:`.
   Otherwise a later size counts too little, and the test can pass although the work grows too fast.

4. Put each counter into one of the two lists:

   - **`constant`**: the count may not grow at all.
   - **`proportional`**: the count may grow as fast as the size and no faster.
     Twice the size allows twice the count.

5. Choose the sizes:

   - The first size is large enough that fixed work is at most half of the count.
     Otherwise the fixed work hides growth that is too fast.
   - The last size is at least four times the first.
   - For work done in batches, every size is a multiple of the batch size.

6. When some work should never happen, nest a budget, because `work_growth` refuses a counter that stays 0:

   ```python
   with measured_work, work_budget(SubprocessRuns("svn") <= 0):
       build(root)
   ```

## Check that it worked

See the test fail once: move a counter that grows into `constant`, and read the counts in the message.

```text
calls of parse_doc grew from 5 to 10 between sizes 5 and 10: constant allows at most 5 at size 10. Counts: 5 at size 5, 10 at size 10, 20 at size 20.
```

## If something goes wrong

- **A `proportional` counter fails although the code is right.**
  Work such as `input_size - 1` calls grows a little faster than the size: 4 calls at size 5 allow 16 at size 20, and 19 happen.
  Limit it with a budget in the block, such as `work_budget(CallsOf(merge) <= input_size - 1)`.
- **A counter was 0 at every size.**
  The name of the program may be misspelled, or the work does not happen in this code.
