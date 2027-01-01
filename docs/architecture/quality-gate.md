---
title: Quality gate
summary: How every change is checked on its way in — the review against its spec, commit hooks and the full checks before a release.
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
  - architecture/decisions/PWB-0004-pytest-as-the-test-framework.md
  - architecture/public-interface.md
  - architecture/ruff-rules.md
  - architecture/docs-tooling.md
  - guides/contributor-setup.md
---

# Quality gate

Changes pass two checkpoints: **review** before they are committed, and **`prek`** hooks when committing (seconds, deterministic).
The [full checks](#full-checks-before-a-release) run by hand before every release, until [CI](#ci-after-push) (automatic checks after a push) runs them.
Rationale: [BASE-0002](decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md) (an [architecture decision record](../meta/glossary.md#adr)), which also asks for CI after every push.

## prek (on commit)

[prek](https://github.com/j178/prek), a fast drop-in reimplementation of `pre-commit`, runs these checks on every commit.
[`.pre-commit-config.yaml`](../../.pre-commit-config.yaml) says what each hook runs and for which files, and [prek's docs](https://prek.j178.dev/) how it works.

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
It checks the whole project, and the full checks before a release run it as a step of its own.
The comments in `.pre-commit-config.yaml` say why.

## Review (before commit)

Every change is reviewed against the docs it implements before it is committed: does the code do what its `specified` docs say, are statuses honest (`specified` → `implemented`), and does nothing contradict an `implemented` doc ([agents/working-from-specs.md](../agents/working-from-specs.md))?
Agent work gets two agent reviews, a spec review and a code review, each in a fresh context, as [Implementing a `specified` doc](../agents/working-from-specs.md#implementing-a-specified-doc) describes.
The maintainer's review comes after them.
Nothing is committed before all of them.
The spec review and the maintainer's review also read the project's [review checklist](review-checklist.md) of steps no tool can detect.
A change that alters behavior is also checked live — the changed command or endpoint is run and its output inspected — not only through its tests.

Pushing goes straight to `origin`, because there is no separate push gate.

## Full checks (before a release)

Before every release, whoever makes it runs these by hand:

- Every `prek` hook on all files, with `prek run --all-files`.
- The full test suite on every [tested version](public-interface.md#supported-versions-and-platform) of Python and `pytest`, with `docker compose run --rm tests-py312` and `docker compose run --rm tests-py314` ([Tests](dev-environment.md#tests)).

These checks are an exception to [BASE-0002](decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md), which asks for CI after every push.
They stand in for CI at every release until CI runs.
The cost is that a skipped hook or a failing test can stay on `main` until the next release.
The exception ends once [CI](#ci-after-push) runs.

## CI (after push)

> **Not built yet.**
> **Milestone:** `later`

CI re-runs the `prek` hooks and the tests on every push, as the backstop for anything committed without them.
The CI system is the project's own choice, recorded in an ADR.

## See also

- [docs-tooling.md](docs-tooling.md) — the `docspecsite check` command.
