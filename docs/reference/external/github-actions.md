---
title: GitHub Actions
summary: Facts about GitHub Actions that CI and publishing depend on, such as how workflows start, run again and what they cost.
layer: reference
status: implemented
milestone: pypi-release
priority: must
components: [quality-gate, deploy]
tags: [reference, integration, ci]
related:
  - architecture/decisions/PWB-0005-publish-to-pypi-from-a-tag.md
  - architecture/decisions/PWB-0006-github-actions-as-the-ci-system.md
  - architecture/quality-gate.md
  - guides/release-a-version.md
---

# GitHub Actions

GitHub Actions runs workflows, which are files in `.github/workflows/`, on GitHub's machines.
This doc holds the facts about it that [CI](../../architecture/quality-gate.md#ci-after-push) and [publishing a release](../../architecture/versioning.md#publishing) depend on.

## Starting a workflow

- A tag filter is a pattern of GitHub's own, not a regular expression: `[0-9]+` is one or more digits, and the dot is not among its special characters ([Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#filter-pattern-cheat-sheet), checked on 2027-01-01).
- On a public repo, by default, the run of a pull request from a first-time contributor starts only after someone with write access approves it.
  A first-time contributor is someone without a merged commit or pull request in the repo ([Managing GitHub Actions settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository), checked on 2027-01-01).
- A **reusable workflow** is one that another workflow starts as a job.
  It runs as if it were part of the workflow that calls it ([Reusing workflow configurations](https://docs.github.com/en/actions/concepts/workflows-and-actions/reusing-workflow-configurations), checked on 2027-01-01).
- A called workflow can only lower the permissions that the caller gives it ([Reusing workflow configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations), checked on 2027-01-01).

## Environments

A workflow that names an environment that does not exist creates it, without protection rules ([Managing environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), checked on 2027-01-01).

## Running a workflow again

- A run, its failed jobs or one job can be started again up to 30 days after the first run, with the same commit and the same tag or branch ([Re-running workflows and jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs), checked on 2027-01-01).
- Re-running the failed jobs also runs the jobs that depend on them, and no others ([Re-running workflows and jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs), checked on 2027-01-01).
- An artifact, a set of files that a run stores, is kept for 90 days by default ([`actions/upload-artifact`, "Retention Period"](https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/README.md#retention-period), checked on 2027-01-01).

## Limits and cost

- A job on GitHub's machines is stopped after 6 hours ([Limits](https://docs.github.com/en/actions/reference/limits), checked on 2027-01-01).
- Standard machines are free for public repos ([Billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), checked on 2027-01-01).
