---
title: CodeRabbit
summary: Facts about CodeRabbit that the review of pull requests depends on, such as its limits, its access and how a review starts.
layer: reference
status: implemented
milestone: pypi-release
priority: should
components: [quality-gate]
tags: [reference, integration, review]
related:
  - architecture/decisions/PWB-0007-coderabbit-reviews-pull-requests.md
  - architecture/quality-gate.md
---

# CodeRabbit

[CodeRabbit](https://www.coderabbit.ai/) is a hosted AI reviewer that comments on pull requests through a GitHub app.
This doc holds the facts about it that [the review of a pull request](../../architecture/quality-gate.md#coderabbit-on-a-pull-request) depends on.

## Plan and limits

- Public repos are reviewed without a subscription or a credit card, on the open-source plan ([Plans](https://docs.coderabbit.ai/management/plans), checked on 2027-01-01).
- That plan allows each developer 1 to 10 reviews of pull requests per hour in a repo, depending on the repo's stars.
  One review covers 100 to 300 files, depending on the project's community and popularity ([Rate limits](https://docs.coderabbit.ai/management/plans#rate-limits), checked on 2027-01-01).
- A review started by a comment counts toward the hourly limit ([Review commands](https://docs.coderabbit.ai/reference/review-commands#review), checked on 2027-01-01).

## Starting a review

- In a public repo with fewer than 10 stars, a review has to be requested, unless CodeRabbit can confirm that the account belongs to a company or an organization.
  From 10 stars on, CodeRabbit can review pull requests automatically ([OSS review eligibility](https://docs.coderabbit.ai/management/plans#oss-review-eligibility), checked on 2027-01-01).
- The comment `@coderabbitai review` asks for a review of the commits pushed since the last one, and `@coderabbitai full review` for a review of every file in the pull request.
  The command stands alone on its line ([Review commands](https://docs.coderabbit.ai/reference/review-commands#review), checked on 2027-01-01).

## The `CodeRabbit` check

CodeRabbit reports each review on the pull request's newest commit as a check named `CodeRabbit`.

- A skipped review shows as skipped, and one stopped by a usage limit as neutral.
  GitHub counts both as passing, although no review happened ([CodeRabbit status check](https://docs.coderabbit.ai/pr-reviews/status-check), checked on 2027-01-01).
- By default, a review that stops because of an error does not fail the check either (`reviews.behavior.status.fail_on_error` in the [settings schema](https://www.coderabbit.ai/integrations/schema.v3.json), checked on 2027-01-01).

## Access to the repo

- The GitHub app asks for read and write access to code, pull requests, issues, checks, commit statuses and workflows.
  It can be installed for selected repos only ([GitHub](https://docs.coderabbit.ai/platforms/github-com), checked on 2027-01-01).
- According to CodeRabbit, an installation used only for reviews never uses the access to workflows ([GitHub](https://docs.coderabbit.ai/platforms/github-com), checked on 2027-01-01).

## Settings and guidelines

- By default, the settings file `.coderabbit.yaml` is read from the pull request's own branch when that branch is in the same repo and the author is trusted.
  On GitHub, a trusted author is an owner, a member, a collaborator or someone with write access.
  For a pull request from a fork or by another author, the file is read from the base commit ([Configuration branch](https://docs.coderabbit.ai/configuration/branch), checked on 2027-01-01).
- CodeRabbit uses the instruction files of coding agents as review criteria without any setting.
  `CLAUDE.md` and `AGENTS.md` in any folder are among them, and each applies to its own folder and everything below it ([Code guidelines](https://docs.coderabbit.ai/knowledge-base/code-guidelines), checked on 2027-01-01).
