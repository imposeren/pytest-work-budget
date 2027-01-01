---
title: PyPI
summary: Facts about PyPI that publishing the package depends on, such as trusted publishing and which uploads it accepts.
layer: reference
status: implemented
milestone: pypi-release
priority: must
components: [deploy]
tags: [reference, integration, packaging, releases]
related:
  - architecture/decisions/PWB-0005-publish-to-pypi-from-a-tag.md
  - architecture/versioning.md
  - guides/release-a-version.md
---

# PyPI

[PyPI](https://pypi.org/) is the public index of Python packages.
This doc holds the facts about it that [publishing a release](../../architecture/versioning.md#publishing) depends on.

## Trusted publishing

With trusted publishing, PyPI accepts uploads from one named workflow and checks the identity that the CI system gives the run.
No PyPI token is stored anywhere.

- For GitHub, a publisher is the repo's owner and name, the workflow's file name and, optionally, a GitHub environment.
  PyPI's docs strongly recommend the environment ([Adding a publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/), checked on 2027-01-01).
- An upload whose workflow or environment does not match the publisher is refused with `invalid-publisher` or `invalid-pending-publisher` ([Troubleshooting](https://docs.pypi.org/trusted-publishers/troubleshooting/), checked on 2027-01-01).
- A reusable workflow cannot be the workflow of a publisher ([Troubleshooting](https://docs.pypi.org/trusted-publishers/troubleshooting/), checked on 2027-01-01).

### Pending publisher

A **pending publisher** is a trusted publisher for a project that does not exist on PyPI yet.

- It is entered under "Publishing" in the account's sidebar, with the name of the future project as one more value ([Creating a project](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/), checked on 2027-01-01).
- The first upload creates the project and turns the entry into an ordinary publisher ([Creating a project](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/), checked on 2027-01-01).
- It does not reserve the name.
  When someone else registers the name first, the entry stops being valid ([Creating a project](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/), checked on 2027-01-01).

## Uploads

- A file name can be used only once, even after the file or the whole project is deleted ([Troubleshooting uploads](https://docs.pypi.org/publishing/troubleshooting/), checked on 2027-01-01).
- Uploading a file again succeeds without a change when the name and the content are those of the file that PyPI has ([source, `legacy.py`](https://github.com/pypi/warehouse/blob/main/warehouse/forklift/legacy.py), checked on 2027-01-01).
- A version with a local part, such as `0.1.1.dev3+g1a2b3c4`, is refused ([source, `metadata.py`](https://github.com/pypi/warehouse/blob/main/warehouse/forklift/metadata.py), checked on 2027-01-01).
- By default, a file may have up to 100 MB and all files of a project together up to 10 GB, or twice as much when an organization on PyPI owns the project.
  An upload over a limit is refused with an HTTP 400 error ([Storage limits](https://docs.pypi.org/project-management/storage-limits/), checked on 2027-01-01).

## Yanked releases

Installers ignore a yanked release unless it is the only one that matches an exact version, given with `==` or `===`.
A release is yanked as a whole, not file by file ([Yanking](https://docs.pypi.org/project-management/yanking/), checked on 2027-01-01).

## Signatures

- The action `pypa/gh-action-pypi-publish` signs the files with the identity of the workflow and uploads the signatures, unless told otherwise ([Producing attestations](https://docs.pypi.org/attestations/producing-attestations/), checked on 2027-01-01).
- Every signing is recorded in a public log of Sigstore, the signing service ([Security model](https://docs.pypi.org/attestations/security-model/), checked on 2027-01-01).
  Records in that log are kept indefinitely and cannot be deleted ([Immutable Record notice](https://lfprojects.org/policies/hosted-project-tools-immutable-records/), checked on 2027-01-01).
