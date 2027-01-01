---
title: "PWB-0003: Hatchling with hatch-vcs as the build backend"
summary: Hatchling builds the package, and its plugin `hatch-vcs` reads the version from the Git tag.
layer: architecture
status: implemented
milestone: first-release
priority: must
decision: accepted
date: 2026-12-31
components: [deploy, dev-environment]
tags: [adr, python, packaging, versioning]
related:
  - architecture/public-interface.md
  - architecture/versioning.md
  - architecture/decisions/BASE-0005-semver-from-git-tags.md
---

# PWB-0003: Hatchling with hatch-vcs as the build backend

## Context

A Python package needs a build backend, which turns the repo into the files that another project installs.
Other projects install this package from its Git URL at a release tag, so the build runs on their machines.
The Git tag `vX.Y.Z` is the only source of the version ([BASE-0005](BASE-0005-semver-from-git-tags.md)).

## Options considered

1. **Hatchling with the plugin `hatch-vcs`** — the plugin reads the version from the Git tag ([its README at 0.5.0](https://github.com/ofek/hatch-vcs/blob/v0.5.0/README.md#version-source), read on 2026-12-31).
   It is one more package at build time.
2. **`uv_build`** — the build backend of `uv`, which is the project's package manager already.
   It cannot read a version from a Git tag, so each release would need the version written into `pyproject.toml`.

## Decision

Option 1, Hatchling with `hatch-vcs`.
The version then has one source, the tag.

## Consequences

- Every build with Git data gets its version without a setting.
  An install through `uv` from the Git URL at the tag `v0.1.0` gives `0.1.0`.
  A build before the first tag, after a tag or from a Git worktree gives a development version.
  Each was tried with a throwaway package.
- A build without Git data stops with an error.
  No fallback version is set, because the tag is the only source of the version.
- The source distribution is limited to [the files that a user of the package needs](../public-interface.md#the-built-package), so the working notes and the files for agents stay out.

### Exception to BASE-0005: an image without Git data

BASE-0005 says that the build derives every version from the tag.
An image that installs the package from a copy without Git data departs from that.
It sets `SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0` for that one step, so the package in such an image reports `0.0.0`.
No release is built that way.
The exception ends once the build of the image gets the Git data.
