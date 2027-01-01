---
title: Set up your machine to contribute
summary: One-time setup for contributing to the project — host tools, commit hooks (`prek`), and daily use.
layer: guides
status: implemented
milestone: foundation
priority: should
components: [quality-gate, dev-environment, agents]
tags: [guide, setup]
related:
  - architecture/dev-environment.md
  - architecture/quality-gate.md
  - agents/claude-code-setup.md
---

# Set up your machine to contribute

After this guide, your commits run the project's hooks.
Why the setup looks like this: [architecture/dev-environment.md](../architecture/dev-environment.md) and [architecture/quality-gate.md](../architecture/quality-gate.md).

## Before you start

- Docker Engine with Compose v2, and Git.
- [Claude Code](https://claude.com/claude-code), for agent-assisted work.
- [`uv`](https://docs.astral.sh/uv/), only if you run the [coverage check](../architecture/quality-gate.md#coverage-of-changed-lines) or install Pyrefly globally ([step 5](#steps)).

## Steps

1. Install [`prek`](https://github.com/j178/prek) (a single binary).
2. In the repo, run `printf 'UID=%s\nGID=%s\n' "$(id -u)" "$(id -g)" >> .env` once, so containers run as your user ([why](../architecture/dev-environment.md#services)).
3. Run `prek install`, which installs the commit hooks from `.pre-commit-config.yaml` for each hook type that its `default_install_hook_types` lists.
4. Run `docker compose run --rm docs-check`: builds the docs image on first use and checks the docs.
5. Only if you use Claude Code: put the Pyrefly version that the project pins on your `PATH` ([why](../architecture/decisions/PYRF-0001-pyrefly-language-server.md)).
   Pyrefly finds the project's `.venv` on its own, which gives it the installed libraries.
   For a virtual environment elsewhere, set `python-interpreter-path` in the project's Pyrefly config.
   There are two ways to put Pyrefly on the `PATH`:
   - From the project's own virtual environment, with [`direnv`](https://direnv.net): write the lines `source_up` and `PATH_add .venv/bin` to `.envrc` in the repo (gitignored), and run `direnv allow`.
     It applies when Claude Code starts in the project directory.
   - Globally, also for sessions started elsewhere: `uv tool install pyrefly==<pinned version>`.

## Daily use

- Commit as usual, and the hooks run automatically.
- Before committing, get the change reviewed against its docs ([architecture/quality-gate.md](../architecture/quality-gate.md#review-before-commit)).
- Push to `origin` as usual.
- To get CodeRabbit's opinion on a pull request, comment `@coderabbitai review` on it ([what it does](../architecture/quality-gate.md#coderabbit-on-a-pull-request)).
- Before a branch without a pull request is merged, run the [full checks](#full-checks).
- To read the docs as a site: `docker compose run --rm docs-build && docker compose up docs-serve`, then open http://127.0.0.1:8071.
  `docker compose run --rm docs build --include-worktree` shows uncommitted edits.
- After a rebase, run `prek run --from-ref <base> --to-ref HEAD`, which checks every file that the branch changed ([why](../architecture/quality-gate.md#prek-on-commit)).

## Full checks

Run this command by hand before a branch without a pull request is merged, because [CI](../architecture/quality-gate.md#ci-after-push) checks only pull requests and `main`:

```
prek run --hook-stage manual --all-files
```

It runs:

- Every commit hook on all files.
- The type check `pyrefly-check`, which `prek run --all-files` leaves out because on a commit it is a `commit-msg` hook.
- The full test suite on every [tested version](../architecture/public-interface.md#supported-versions-and-platform) of Python and `pytest`, in the services `tests-py312` and `tests-py314` ([Tests](../architecture/dev-environment.md#tests)).

## Check that it worked

- `prek run --all-files` runs every hook except the type check and the tests, and passes on a clean checkout.

## If something goes wrong

- Hooks fail on files you didn't touch: run `prek run --all-files` on a clean `main` to see whether the problem is already there.
- A commit made with `--no-verify` skips the hooks, and nothing checks it until [CI](../architecture/quality-gate.md#ci-after-push) runs on its pull request or on `main`.
  Run the [full checks](#full-checks) by hand.
- A docs command stops with "Permission denied" for a file in `site/` or `.docspecsite-cache/`, or one of those folders belongs to another user: the container ran under another user ID than yours.
  Add the two lines to `.env` as in [Steps](#steps), give those folders back with `sudo chown -R "$(id -u):$(id -g)" <folder>`, and run the command again.
