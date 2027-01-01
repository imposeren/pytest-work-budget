---
title: Development environment
summary: How the project runs on a developer's machine — Docker Compose as the single entry point, and what the host needs.
layer: architecture
status: implemented
milestone: foundation
priority: must
components: [dev-environment]
tags: [docker, compose, local-dev]
related:
  - architecture/decisions/BASE-0003-docker-compose-as-entry-point.md
  - architecture/decisions/PYCHK-0001-prebuilt-python-checks.md
  - architecture/decisions/COV-0001-diff-cover-for-changed-lines.md
  - architecture/docs-tooling.md
  - guides/contributor-setup.md
---

# Development environment

The docs tools and the project's own services and tools run through **Docker Compose**, defined in `compose.yaml` at the repo root.
The commit hooks, and `uv` through them, run with `prek` on the host, and the [coverage check](quality-gate.md#coverage-of-changed-lines) runs there with `uvx`.
One hook, `pyrefly-check`, runs Pyrefly in a [test service](#tests).
Rationale: [BASE-0003](decisions/BASE-0003-docker-compose-as-entry-point.md) (an [architecture decision record](../meta/glossary.md#adr)).

## Host requirements

| Tool | Required | Why |
| -- | -- | -- |
| Docker Engine + Compose v2 | yes | Runs the services below. |
| Git | yes | Source and doc versions. |
| `prek` | yes, for contributors | Commit hooks ([quality-gate.md](quality-gate.md)). |
| Pyrefly | only for agent-assisted work | The language server that agents use ([PYRF-0001](decisions/PYRF-0001-pyrefly-language-server.md)). |
| `uv` | only for the coverage check and a global install of Pyrefly | Runs `diff-cover` ([COV-0001](decisions/COV-0001-diff-cover-for-changed-lines.md)), and installs Pyrefly globally ([setup guide](../guides/contributor-setup.md#steps)). |

## Dependency cooldown

The project's `pyproject.toml` sets two keys under `[tool.uv]` ([PYCHK-0001](decisions/PYCHK-0001-prebuilt-python-checks.md)):

```toml
[tool.uv]
required-version = ">=0.13.7"
exclude-newer = "14 days"
```

- `exclude-newer = "14 days"`: `uv lock` takes only package versions uploaded to the index at least 14 days before it resolves, for direct and transitive dependencies ([uv docs at tag 0.13.7, "Dependency cooldowns"](https://github.com/astral-sh/uv/blob/0.13.7/docs/concepts/resolution.md#dependency-cooldowns)).
  `uv lock --check` stays satisfied as time passes.
  `uv` resolves again only on `--upgrade`, `--refresh` or a changed requirement.
  Whatever installs from the lock (`uv sync`, the project's containers) gets what the lock holds.
- `required-version = ">=0.13.7"`: 0.13.7 is the `uv` version the commit hooks pin, with which the cooldown was checked.
  An older `uv`, from 0.9.17 on, stops with `uv`'s version error instead of locking.
  `uv` before 0.9.17 cannot read the span: it only warns that it cannot parse `pyproject.toml`'s settings, ignores the floor with them, and locks without the cooldown.
  The `uv-lock` commit hook ([quality-gate.md](quality-gate.md#prek-on-commit)) then reports the lock as out of date.

The lock is written with the `uv` that the `uv-lock` hook pins, so `uv` on the host is optional for writing the lock: `prek exec uv-lock -- uv lock`.
The same form runs any other `uv` command, such as `prek exec uv-lock -- uv lock --upgrade`.
A new project writes its first lock this way, after setting `requires-python` in `pyproject.toml` to its Python version.
The `uv-lock` hook fails until `uv.lock` exists.

A release needed sooner (a security fix, or a requirement only a newer version meets) is let through for its package alone with an `exclude-newer-package` entry under `[tool.uv]` that gives a shorter duration, e.g. `exclude-newer-package = { setuptools = "2 days" }`.
The value is not `false`, which would lift the cooldown for that package for good.
The entry is removed in the first `uv lock --upgrade` after that release is older than 14 days.
Nothing removes it automatically, because exemptions are rare enough to track by hand.

## Services

| Service | Profile | Purpose |
| -- | -- | -- |
| `docs` | `docs` (run-once) | Any `docspecsite` command, e.g. `docker compose run --rm docs list --status specified`. Built from `docspecsite`'s repo at the pinned tag ([docs-tooling.md](docs-tooling.md#version)). |
| `docs-check` | `docs` (run-once) | `docspecsite check` |
| `docs-build` | `docs` (run-once) | `docspecsite build` → `./site` |
| `docs-serve` | `docs` | Pinned official Caddy image (`caddy:2.11.8`) serving `./site` with `docker/docs-serve/Caddyfile`, published on the host as **`127.0.0.1:8071`**. |

`docs-serve` takes `./site` and the `Caddyfile` from the repo mounted read-only, so Docker never creates a root-owned `./site`, and an edited `Caddyfile` is picked up after a restart.
Before the first `docs-build` there are no pages to serve, so every address answers "not found" until `docs-build` has run.
`docs-serve` sends pages with `Cache-Control: no-cache`, so a normal reload shows a rebuilt site.

A project adds its own services (application, database, tools) to the same file.

Conventions:

- The repo is bind-mounted at `/repo` in tool containers.
  Generated output is written to gitignored directories (`site/`, `.docspecsite-cache/`).
- Containers run as the host user's UID/GID (`user: "${UID:-1000}:${GID:-1000}"`) so generated files are not root-owned.
  `bash` and `zsh` do not export `UID`, and `bash` has no `GID`, so without them every container runs as 1000:1000.
  [The setup guide](../guides/contributor-setup.md#steps) has the command that sets them once in `.env` (gitignored).
- Configuration via `.env` (gitignored) with a committed `.env.example`, once there is configuration.
- Run-once tools use `docker compose run --rm <service>`, and long-running ones use `docker compose up`.
- Machine-specific changes go in a `compose.override.yaml`, which Docker Compose loads automatically and Git ignores.
  For example, to build `docspecsite` from a local checkout instead of its Git tag, override `services.docs.build.context`.

## Tests

Two run-once services of the profile `tests` run the package's tests, each with one of the [supported versions](public-interface.md#supported-versions-and-platform) of Python and of `pytest`:

- `tests-py312` has the oldest supported Python and `pytest`.
- `tests-py314` has the newest supported Python and `pytest`.
  Its run of the full suite writes the coverage report, which shows the lines that no test ran.

`docker compose run --rm tests-py312` runs the full suite, and `docker compose run --rm tests-py312 pytest <path>` runs a part of it.
`prek run --hook-stage manual --all-files` runs every hook, the type check and the full suite of both services.

Each test carries the marker of its group:

- `main_case`: any test of normal use or of security, and an edge case whose failure does real harm.
- `side_case`: an edge case that can happen in normal use, but whose failure does little harm.
- `rare_case`: a case that happens only when someone breaks the setup on purpose.

[quality-gate.md](quality-gate.md#prek-on-commit) says when the tests run.

## See also

- [docs-tooling.md](docs-tooling.md) — the docs tool, its pinned version and its settings.
