---
title: Release a version
summary: How to publish a new version of the package on PyPI, and what to do when a release fails or turns out wrong.
layer: guides
status: specified
milestone: pypi-release
priority: must
components: [deploy]
tags: [guide, releases]
related:
  - architecture/versioning.md
  - architecture/quality-gate.md
  - architecture/decisions/PWB-0005-publish-to-pypi-from-a-tag.md
  - reference/external/pypi.md
  - reference/external/github-actions.md
---

# Release a version

Use this guide to publish the current `main` as a new version on PyPI, the public index of Python packages.
Pushing the release tag is the only step: a workflow on GitHub then checks the package and uploads it.
Why it works this way: [PWB-0005](../architecture/decisions/PWB-0005-publish-to-pypi-from-a-tag.md).

## Before you start

- You can push tags to the repo.
- PyPI knows the workflow ([Connect PyPI to the workflow](#connect-pypi-to-the-workflow)).
- Everything that belongs to the release is on `main`.
  The PyPI page of a version always shows the README of its tag.

## Steps

1. Choose the version by [what each part means](../architecture/versioning.md#what-each-part-means).

2. Tag the newest commit of `main` on GitHub, here for the version `0.2.0`:

   ```
   git fetch origin main && git tag -a v0.2.0 -m "v0.2.0" origin/main
   ```

   Naming `origin/main` keeps commits that exist only on your machine out of the release.

   When the release breaks something, say so in the place that [Upgrading between releases](../meta/versioning.md#upgrading-between-releases) names for it.
   Before `v1.0.0`, that place is the tag's message.

3. Push the tag:

   ```
   git push origin v0.2.0
   ```

The push starts the workflow `release`.
Its first jobs build the package and run [the checks of CI](../architecture/quality-gate.md#ci-after-push) on it.
When all pass, the job "Upload to PyPI" uploads the files that were tested.

## Check that it worked

- The run of the workflow `release` on the repo's "Actions" page passed.
- `https://pypi.org/project/pytest-work-budget/` shows the new version.

## If something goes wrong

An upload to PyPI is final, so first find out whether PyPI has a file of the version.
`https://pypi.org/project/pytest-work-budget/0.2.0/#files` lists them, and the log of the upload job shows what was sent.

- **No run of the workflow `release` appears on the "Actions" page.**
  Nothing was uploaded.
  - The tag does not have the form `vMAJOR.MINOR.PATCH`: delete it with the commands of [Move the tag](#move-the-tag), using its name, and push the right one.
  - GitHub Actions was down: once it is back, delete the tag on GitHub only, with `git push --delete origin v0.2.0`, and push the same tag again.
- **A check fails because of the code.**
  Nothing was uploaded.
  Fix `main`, then [move the tag](#move-the-tag) to the fixed commit.
- **The package does not have the version of the tag.**
  Nothing was uploaded.
  The commit has another release tag, or the tag was made without `-a`.
  [Move the tag](#move-the-tag), and make it with `git tag -a`.
  A commit with another release tag needs a new commit first.
- **The upload fails before any file is sent,** for example because the publisher on PyPI is missing or does not match.
  Fix the cause and [run the failed job again](#run-the-failed-job-again).
  When that is no longer possible, [move the tag](#move-the-tag).
- **The upload fails and PyPI has a file, or may have one.**
  Leave the tag where it is, because a new build could differ from the file on PyPI.
  [Run the failed job again](#run-the-failed-job-again), which uploads the same files.
  When that is no longer possible, or the files are wrong, release the next patch version.
- **An outage or GitHub's time limit stops a job.**
  The workflow does not start again by itself.
  Once the service is back, [run the failed job again](#run-the-failed-job-again), without moving the tag.
- **A published version turns out wrong.**
  Yank it on the project's release page on PyPI, so that [installers skip it](../reference/external/pypi.md#yanked-releases).
  A project that pins exactly this version still gets it.
  Then release the next patch version, and leave the old tag where it is.

### Run the failed job again

Open the run on the "Actions" page and choose "Re-run failed jobs", not "Re-run all jobs", which would build the package again.
GitHub allows it for [30 days](../reference/external/github-actions.md#running-a-workflow-again).

### Move the tag

Do this only when PyPI has no file of the version.
Delete the tag, then tag the newest commit of `main` and push the tag again, as in [Steps](#steps):

```
git push --delete origin v0.2.0
git tag --delete v0.2.0
```

## Connect PyPI to the workflow

Do this before the first release, and again when the repo, the workflow file or the package gets another name.

While the package is not on PyPI, open "Publishing" in the PyPI account and add a [pending publisher](../reference/external/pypi.md#pending-publisher) for GitHub with these values:

- **PyPI project name** is `pytest-work-budget`.
- **Owner** is `imposeren`.
- **Repository name** is `pytest-work-budget`.
- **Workflow name** is `release.yml`.
- **Environment name** is `pypi`.

Once the package is on PyPI, the same values without the project name go into the project's "Publishing" page there.

Nothing else is set up by hand: the project on PyPI and the environment `pypi` on GitHub come into being at the first release ([PyPI](../reference/external/pypi.md#pending-publisher), [GitHub](../reference/external/github-actions.md#environments)).

Until the first upload, the name is [not reserved](../reference/external/pypi.md#pending-publisher).
When someone else registers it first, the upload is refused and running the job again does not help: the package needs another name, and a new pending publisher with that name.
