---
title: Versioning and releases
summary: How the project's releases are versioned and published.
layer: architecture
status: [implemented, specified]
components: [deploy]
tags: [versioning, releases, semver]
related:
  - architecture/decisions/BASE-0005-semver-from-git-tags.md
  - architecture/decisions/PWB-0003-hatchling-with-hatch-vcs.md
  - architecture/decisions/PWB-0005-publish-to-pypi-from-a-tag.md
  - architecture/public-interface.md
  - architecture/quality-gate.md
  - guides/release-a-version.md
  - reference/external/pypi.md
---

# Versioning and releases

A **release** is a Git tag `vMAJOR.MINOR.PATCH` on `main` ([SemVer](https://semver.org/), semantic versioning).
Why this scheme: [BASE-0005](decisions/BASE-0005-semver-from-git-tags.md) ([architecture decision record](../meta/glossary.md#adr)).

## What each part means

The version describes compatibility of the project's **public interface**: whatever others depend on, such as an HTTP API, a library's programming interface, a command line or a file format.
[The public interface](public-interface.md#what-a-major-version-protects) says what that is in this package.

The part a release bumps:

- **MAJOR**: the public interface changes incompatibly (something is removed or renamed, an input becomes required, or an output changes shape).
- **MINOR**: new features, including backward-compatible additions to the interface.
- **PATCH**: fixes and internal changes with no new features and an unchanged interface.

Before `v1.0.0`, the interface is not considered stable: incompatible changes bump MINOR.

## Where the version lives

- The **Git tag** is the only source of truth for the version.
  The headings of the upgrade guide and `CHANGELOG.md` name releases, but the build does not read the version from them.
- The build derives the version from the tag, so what it builds reports the same version.
  [PWB-0003](decisions/PWB-0003-hatchling-with-hatch-vcs.md) names the tool that does it, and the one exception.
- Builds from untagged commits get a development version.
  It is derived from the commit ID and, once a release tag exists, from the last tag.

## Publishing

> **Not built yet.**
> **Milestone:** `pypi-release`, `must`

A pushed release tag publishes the version on PyPI, the public index of Python packages ([PWB-0005](decisions/PWB-0005-publish-to-pypi-from-a-tag.md)).
The workflow [`release.yml`](../../.github/workflows/release.yml) first runs [the checks of CI](quality-gate.md#ci-after-push) on the tagged commit, and then uploads the files that they tested.
Only the upload job can identify itself to PyPI.
It runs in the GitHub environment `pypi`, which the [publisher on PyPI](../reference/external/pypi.md#trusted-publishing) names and which has no approval step.
Before the upload, it checks that the files have the version of the tag.
When a check fails, nothing is uploaded.
The steps, and what to do when one fails: [Release a version](../guides/release-a-version.md).
