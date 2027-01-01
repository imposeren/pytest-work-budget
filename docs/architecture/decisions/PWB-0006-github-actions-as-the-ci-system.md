---
title: "PWB-0006: GitHub Actions as the CI system"
summary: GitHub Actions checks every push to `main` and every pull request, and runs the tests against the built package.
layer: architecture
status: implemented
milestone: pypi-release
priority: must
date: 2027-01-01
components: [quality-gate]
tags: [adr, quality, ci]
related:
  - architecture/quality-gate.md
  - architecture/decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md
  - architecture/decisions/BASE-0003-docker-compose-as-entry-point.md
  - architecture/decisions/PWB-0005-publish-to-pypi-from-a-tag.md
  - reference/external/github-actions.md
---

# PWB-0006: GitHub Actions as the CI system

## Context

[BASE-0002](BASE-0002-quality-gate-no-mistakes-and-prek.md) asks for [CI](../glossary.md) and leaves the system to the project.
The repo is public and on GitHub.
CI also builds the files that a release uploads ([PWB-0005](PWB-0005-publish-to-pypi-from-a-tag.md)).
So the options are judged first by whether CI tests those files, not the source.
Then comes how little of our own there is to maintain, which counts more than having fewer outside actions or one list of tested versions.

## Options considered

Which system:

1. **GitHub Actions** — no further account, results on the commit and the pull request, and accepted by PyPI for uploads without a token.
   Its workflow files work only on GitHub, so a move to another host means writing them again.

No other service was compared, because each needs a second account and a connection to keep.

How the tests run there:

1. **With `uv` on GitHub's machine, against the built wheel** — tests what users install, but the tested versions are listed twice.
2. **In the services of `compose.yaml`** — one list of tested versions.
   Ruled out: those services test the mounted source.

How the package is built and the hooks run:

1. **The ready-made actions `hynek/build-and-inspect-python-package` and `j178/prek-action`** — little to maintain.
   The first also checks the wheel's contents and that PyPI can show the README.
2. **Steps of our own with `uv build` and `prek`** — fewer outside actions, but those checks are ours to set up.
   Close second.

## Decision

Option 1 of each: GitHub Actions, the tests with `uv` against the built wheel, and the ready-made actions for the build and the hooks.
CI then tests the files that a release uploads, with little of our own to maintain.

## Consequences

- CI checks a push to `main` and a pull request ([what it runs](../quality-gate.md#ci-after-push)).
  A push to a branch with an open pull request is checked by the run of that pull request.
  A push to a branch without one is not checked until a pull request is opened or the branch reaches `main`.
- CI is no gate ([what a failure does](../quality-gate.md#ci-after-push)), as BASE-0002 has no push gate.
- Runs are [free while the repo is public](../../reference/external/github-actions.md#limits-and-cost).

### Exception to BASE-0003: the tests in CI

[BASE-0003](BASE-0003-docker-compose-as-entry-point.md) says that people, agents and CI use the same Docker Compose services.
The CI workflow departs from that: it runs the tests and the type check with `uv`, directly on GitHub's machine.
The reason is that CI tests the built wheel, while the services test the mounted source.
The type check reads the source in both places.
It runs in the same job because the locked packages that it needs are already installed there.
The cost is that the tested pairs of Python and `pytest` stand in both `compose.yaml` and the workflow.
The exception ends for the tests and the type check together, once a service can test a built wheel.
