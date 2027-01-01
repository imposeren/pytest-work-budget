---
title: "PWB-0007: CodeRabbit reviews pull requests"
summary: CodeRabbit, a hosted AI reviewer, gives one more opinion on a pull request, and blocks nothing.
layer: architecture
status: implemented
milestone: pypi-release
priority: should
date: 2027-01-01
components: [quality-gate]
tags: [adr, quality, review]
related:
  - architecture/quality-gate.md
  - architecture/decisions/BASE-0002-quality-gate-no-mistakes-and-prek.md
  - architecture/decisions/PWB-0006-github-actions-as-the-ci-system.md
  - reference/external/coderabbit.md
---

# PWB-0007: CodeRabbit reviews pull requests

## Context

[BASE-0002](BASE-0002-quality-gate-no-mistakes-and-prek.md) puts the review before the commit.
It weighed a hosted review bot as the only review and did not choose it, because feedback comes after the push and the review is tied to a vendor.
That decision stands.
The question here is whether a pull request gets a hosted review in addition to the reviews before a commit.

## Options considered

1. **CodeRabbit** — one more opinion, from a reviewer set up outside this project, with nothing of our own to run.
   It gives a third party write access to the repo, and its findings take time to sort.
2. **No hosted reviewer** — the reviews before a commit stay the only ones.
   No outside access and nothing to sort, but also no outside opinion.

No other hosted reviewer was compared, because the maintainer chose CodeRabbit.

## Decision

Option 1, CodeRabbit, next to the reviews before a commit and not in place of any of them.
The further opinion is worth the access, because it costs no money and blocks nothing.

## Consequences

- Reviews are [free while the repo is public](../../reference/external/coderabbit.md#plan-and-limits).
- While the repo [has few stars](../../reference/external/coderabbit.md#starting-a-review), [a comment starts the review](../quality-gate.md#coderabbit-on-a-pull-request).
- The GitHub app gets [write access to code, pull requests and workflows](../../reference/external/coderabbit.md#access-to-the-repo).
  So whoever controls the app could change files in the repo.
- The code goes to a third party, which could read it anyway, because the repo is public.
- Findings can be wrong, and the maintainer decides which ones to act on.
