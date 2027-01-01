---
title: Quality gate
summary: How every change is checked on its way into the project, by people, agents and automatic checks.
layer: architecture
status: [implemented, specified]
milestone: foundation
priority: must
components: [quality-gate]
tags: [quality, git-hooks, review, agents]
related:
  - architecture/decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md
  - architecture/decisions/BASE-0004-mdformat-for-markdown.md
  - architecture/decisions/PYCHK-0001-prebuilt-python-checks.md
  - architecture/decisions/COV-0001-diff-cover-for-changed-lines.md
  - architecture/decisions/PWB-0004-pytest-as-the-test-framework.md
  - architecture/ruff-rules.md
  - architecture/docs-tooling.md
  - guides/contributor-setup.md
---

# Quality gate

Changes pass two checkpoints: **review** before they are committed, and **`prek`** hooks when committing (seconds, deterministic).
Until the project has [CI](#ci-after-push) (automatic checks after a push), the [full checks](../guides/contributor-setup.md#full-checks) are run by hand before every merge and every release.
Rationale: [BASE-0002](decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md) (an [architecture decision record](../meta/glossary.md#adr)).

## prek (on commit)

[`prek`](https://github.com/j178/prek), a fast drop-in reimplementation of `pre-commit`, runs these checks on every commit.
[`.pre-commit-config.yaml`](../../.pre-commit-config.yaml) says what each hook runs and for which files, and [`prek`'s docs](https://prek.j178.dev/) say how it works.

| Hook | Checks |
| -- | -- |
| `docs-check` | The docs' front matter, links, indexes and vocabulary ([docs-tooling.md](docs-tooling.md)). |
| `mdformat` | Consistent Markdown, never re-wrapping lines ([BASE-0004](decisions/BASE-0004-mdformat-for-markdown.md)). |
| `no-fixed-config-dir` | The Claude Code config directory is written as `${CLAUDE_CONFIG_DIR:-~/.claude}`, never as a fixed path. |
| standard hygiene | Whitespace, YAML validity and large files. |
| `ruff-check`, `ruff-format` | Python style and common bugs ([ruff-rules.md](ruff-rules.md), [PYCHK-0001](decisions/PYCHK-0001-prebuilt-python-checks.md)). |
| `pyrefly-check` | Python types ([PYCHK-0001](decisions/PYCHK-0001-prebuilt-python-checks.md)). |
| `uv-lock` | `uv.lock` matches `pyproject.toml`, dependency cooldown included ([dev-environment.md](dev-environment.md#dependency-cooldown)). |

A project adds the hooks for its other languages and tools (linters, formatters, type checkers) next to these, with an ADR for each tool choice.

`pyrefly-check` runs the project's own Pyrefly in the test service [`tests-py312`](dev-environment.md#tests), where the project's dependencies are installed.
Every other hook runs in an environment that `prek` creates.
So the host needs `prek`, and Docker Compose for `pyrefly-check`.

A rebase does not run the hooks.
How to check the files of a rebased branch is in [the setup guide](../guides/contributor-setup.md#daily-use).

Tests do not run on a commit: work in progress is committed often, and a test run would slow down each of those commits.
Run them by hand: the tests of what changed when a piece of work is done, and the full suite before a branch is merged.
The test services, the coverage report and the test groups are in [Tests](dev-environment.md#tests).

Commits whose message starts with `wip:` (work in progress) can get lighter handling by the hooks, such as skipping slow checks.
The template ships no such check.
A project that adds one makes it a `commit-msg` hook, since only that stage sees the message: it skips a `wip:` commit and runs on every other one.
It checks the whole project, and `prek run` leaves it out, so it also gets an entry in the `manual` stage, which the [full checks](../guides/contributor-setup.md#full-checks) run.
The comments in `.pre-commit-config.yaml` say why.

## Coverage of changed lines

A run of the full suite writes a coverage report, `.coverage-reports/coverage.xml`, which says which lines the tests ran.
A run of a part of the tests does not write it, because it would show lines as missed that other tests cover.
`pytest-cov` writes it when `docker compose run --rm tests-py314` runs without a command of its own, and its settings are in [`pyproject.toml`](../../pyproject.toml).
The runs on Python 3.12 write no report.

The report names the source folder `src` and each file by its path in that folder, which together lead to the file from the repo root.
A path inside a container, such as `/repo/src`, is not found on the host, so `relative_files` in `pyproject.toml` makes the paths relative.

`diff-cover` compares the report with the branch's changed lines ([COV-0001](decisions/COV-0001-diff-cover-for-changed-lines.md)).
Run it from the repo root:

```
uvx diff-cover==12.0.0 .coverage-reports/coverage.xml --compare-branch=main --include-untracked
```

It runs no tests.
It lists the changed lines that no test ran, only in files that the report contains.
The output `No lines with coverage information in this diff.` has two possible causes: the branch changes no measured line, or the paths in the report are wrong.
A file with a wrong path is left out without a message, so after a change to how the report is written, check once that the output names a changed file.

No commit hook and no CI step reads the report.
Which lines need a test, and when the check is run: [agents/working-from-specs.md](../agents/working-from-specs.md#coverage-of-changed-lines).

## Review (before commit)

Every change is reviewed against the docs it implements before it is committed: does the code do what its `specified` docs say, are statuses honest (`specified` → `implemented`), and does nothing contradict an `implemented` doc ([agents/working-from-specs.md](../agents/working-from-specs.md))?
Agent work gets two agent reviews, a spec review and a code review, each in a fresh context, as [Implementing a `specified` doc](../agents/working-from-specs.md#implementing-a-specified-doc) describes.
The maintainer's review comes after them.
Nothing is committed before all of them.
The spec review and the maintainer's review also read the project's [review checklist](review-checklist.md) of steps no tool can detect.
A change that alters behavior is checked through its tests and also live: the changed command or endpoint is run, and its output is inspected.

Pushing goes straight to `origin`, because there is no separate push gate.

## CI (after push)

> **Not built yet.**
> **Milestone:** `later`

CI (continuous integration) reruns the `prek` hooks and the tests on every push, as the backstop for anything committed without them.
The CI system is the project's own choice, recorded in an ADR.

A new project has no CI, and usually adds it later.
Until then, the [full checks](../guides/contributor-setup.md#full-checks) are run by hand.

## See also

- [docs-tooling.md](docs-tooling.md) — the `docspecsite check` command.
