---
title: Versioning and releases
summary: How the project's releases are versioned — what a version number means and where it is defined.
layer: architecture
status: implemented
components: [deploy]
tags: [versioning, releases, semver]
related:
  - architecture/decisions/BASE-0005-semver-from-git-tags.md
  - architecture/decisions/PWB-0003-hatchling-with-hatch-vcs.md
  - architecture/public-interface.md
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
