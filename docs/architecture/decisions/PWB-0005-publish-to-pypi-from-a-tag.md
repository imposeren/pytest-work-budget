---
title: "PWB-0005: Publish to PyPI from a tag, with trusted publishing"
summary: Pushing a release tag starts a GitHub workflow that uploads the tested files to PyPI without a stored token.
layer: architecture
status: specified
milestone: pypi-release
priority: must
date: 2027-01-01
components: [deploy]
tags: [adr, packaging, releases, security]
related:
  - architecture/versioning.md
  - architecture/decisions/PWB-0003-hatchling-with-hatch-vcs.md
  - architecture/decisions/PWB-0006-github-actions-as-the-ci-system.md
  - guides/release-a-version.md
  - reference/external/pypi.md
  - reference/external/github-actions.md
---

# PWB-0005: Publish to PyPI from a tag, with trusted publishing

## Context

An install by name needs the package on [PyPI](../../reference/external/pypi.md), the public index of Python packages.
An upload is final: [a file name cannot be used again](../../reference/external/pypi.md#uploads).
So the options are judged first by whether the uploaded files are the tested ones and no upload token is stored, and then by whether a release takes one step.
After that comes how little of our own there is to maintain, which counts more than having fewer outside actions.
The PyPI page of a version also needs working links to the docs of that version.

## Options considered

How a release is uploaded:

1. **A workflow on the release tag, with [trusted publishing](../../reference/external/pypi.md#trusted-publishing)** — one step per release and no token.
   The publisher entered on PyPI must match the names of the repo, the workflow and the environment.
2. **By hand with `uv publish`** — no workflow, but the checks depend on someone following the steps.
   Ruled out: a token is stored on a machine.

Where the uploaded files come from:

1. **The release workflow calls the CI workflow and uploads what it built** — the tested files are the uploaded ones.
   Each release repeats the checks that `main` already passed.
2. **The release workflow builds again** — each workflow stands alone.
   Ruled out: the uploaded files are not the tested ones.
3. **The tag is pushed only after CI passed on `main`** — nothing runs twice, but it depends on someone looking first.
   Close second.

What uploads the files:

1. **`pypa/gh-action-pypi-publish`** — little to maintain, and it signs the files.
   Other people's code runs in the job that may upload.
2. **`uv publish` in a step of our own** — one outside action fewer, but the signing is ours to set up.
   Close second.

How the README's relative links work on PyPI:

1. **`hatch-fancy-pypi-readme`** — a Hatchling plugin that rewrites the links in the built package only, so a version's page links to the docs of its own tag.
   It is one more package at build time.
2. **Absolute links written by hand** — no plugin, but the page of an old version links to the docs of `main`.
   Close second.

## Decision

Option 1 of each: a tag-started workflow that calls CI and uploads its files with trusted publishing and `pypa/gh-action-pypi-publish`, and `hatch-fancy-pypi-readme` for the README.
Only a workflow on the tag that calls CI and uploads its files always uploads the tested ones, without a stored token.
`pypa/gh-action-pypi-publish` also signs the files, which leaves less of our own to maintain.
With `hatch-fancy-pypi-readme`, the page of each version links to the docs of its own tag.

## Consequences

- Pushing a release tag is the only step of a release ([the guide](../../guides/release-a-version.md)).
  Nobody approves the upload ([how the workflow uploads](../versioning.md#publishing)).
- The workflow does not check that the tag is on `main`.
  A tag elsewhere still uploads only files that passed the checks.
- When the version that the build takes from Git differs from the tag's version, the workflow stops before the upload.
  Without that check, PyPI could [accept an older version's identical files](../../reference/external/pypi.md#uploads) again, and the run would pass without a release.
- Each release leaves a [permanent public record](../../reference/external/pypi.md#signatures) that names the repo and the workflow, also after the release is deleted from PyPI.
- Every build needs `hatch-fancy-pypi-readme`, including the build that an install from the Git URL runs.
