# pytest-work-budget — Claude Code guide

A Python package for `pytest` tests that limits how much work code does, by counting calls and subprocesses instead of measuring time.
Repo: https://github.com/imposeren/pytest-work-budget.

**This project is documentation-driven: the guides, the docstrings of the public names and the architecture docs are the spec. Code follows them.**

## Start here

- Doc map: `docs/index.md`.
  Agent guide: `docs/agents/index.md` (read it before changing any doc or code).
- Read **summaries first** and go deeper only as needed: `docs/agents/reading-strategy.md`.
- This project has no `behavior`, `scenarios` and `ui` layers, and none is added (`docs/index.md#where-the-rules-are`).
  Each fact is written out in one place:
  - `docs/guides/` holds how to use the package.
  - The docstring of a public name holds its exact rules: what it accepts, does and refuses.
  - `docs/architecture/` holds how it works inside and why, and `docs/architecture/decisions/` holds the decisions.
- This split replaces what `docs/meta/`, `docs/agents/` and the agents and skills in `.claude/` say about behavior, scenario and UI docs.
  Their "Requirements fulfilled" section is left out of architecture docs too.
- `docs/reference/code/` is **generated** (from the code and docstrings). Never hand-edit it.
  Link to the generated code reference with `code:<dotted.path>`.
  `docs/reference/external/` is hand-written: facts about the third-party platforms the project depends on.
- Glossaries: `docs/meta/glossary.md` (doc terms), `docs/architecture/glossary.md` (technical).
  Spell out or link terms on first use.
- Step-by-step procedures: `docs/guides/`. Milestones: `docs/roadmap.md`.
  The roadmap's last row, `later`, holds what is not prioritized.
  Docs carry the front-matter fields `milestone` and `priority`, except glossaries.
  Nothing is built from a `draft` or `parked-draft` doc (`docs/meta/lifecycle.md#drafts`).
- How docs are written: `docs/meta/index.md`. Templates: `docs/meta/templates/`.
- ADRs are numbered `<PREFIX>-NNNN`.
  This repo's prefix is `adr_prefix` in `docspecsite.toml`, and `BASE-*` ADRs come from the template, listed in `external_adr_prefixes` (`docs/meta/structure.md#adr-ids`).

## Hard rules

01. Docs before (or with) code, and code must not contradict an `implemented` doc.
02. **Delete or rename a doc only when the task says so.**
    When the task does not say whether a redirect doc stays in the doc's place, ask.
    The commit message and the links to the doc follow `docs/meta/versioning.md#deleting-and-renaming`.
03. Write docs as the target state in present tense, except in a `draft` or `parked-draft` doc (`docs/meta/lifecycle.md#drafts`).
    No TODOs, change requests or bug reports in docs.
04. Keep the front-matter field `status` honest: `specified` = to do, `changed` = to do over an older form, `implemented` = true in the code.
    A partly built doc lists several and gives the sections that differ status notes (`docs/meta/lifecycle.md#partly-built-docs`).
05. A technical choice not covered by an ADR (architecture decision record, in `docs/architecture/decisions/`) → write a `decision: proposed` ADR and ask.
06. Every doc has front matter with the fields `title, summary, layer, status, components, tags, related`.
    Glossaries have no build status (`docs/meta/lifecycle.md#docs-without-a-build-status`).
    Components come from `docs/architecture/components.md`.
07. Body links are relative to the file, but front-matter paths are relative to `docs/`.
    All links must resolve.
08. Don't commit unless asked.
    Each commit becomes a permanent doc version, so subjects for doc changes describe the spec change (`spec: …`).
09. Before handing code over for review or proposing a commit, do these steps (`docs/agents/working-from-specs.md#implementing-a-specified-doc`, the step that runs the checks and gets the change reviewed):
    - Run the commit hooks (`prek run` on the staged change) and the tests.
    - Get the change reviewed in a fresh context against the docs it implements and the triggered items of `docs/architecture/review-checklist.md`.
    - Get its code reviewed separately.
    - Check behavior changes live.
    - Say if the review was skipped, and why.
10. Before removing, reverting or rewriting something done for the work under way (in this session or in this branch's earlier commits) because a rule or an instruction seems to call for it, stop and ask.
    An undo the user asks for covers what was done only for the reason they name, so a fix that is right on its own stays.

## Design and planning (superpowers skills)

Design → specs → plan, as in `docs/agents/working-from-specs.md#designing-before-specifying`.
This overrides the skills' defaults.

- An idea goes to a draft doc only when the user asks, and an agent may propose it (`docs/agents/working-from-specs.md#sharing-a-draft-or-an-idea`).
- A plan for work that touches two or more docs in one layer, or sections of a partly built doc, starts with a task brief from the `task-collector` agent (`docs/agents/working-from-specs.md#preparing-a-task-brief`).
- Design notes and plans go to `notes/<topic>/design.md` and `notes/<topic>/plan.md` on the work branch and stay there (`docs/meta/structure.md#outside-docs`), never `docs/superpowers/`.

## Commands (via Docker Compose)

Summary of [Development environment](docs/architecture/dev-environment.md#development-environment) (open it only if you need a fact missing here): the docs tools run in containers, and the commit hooks run with `prek` on the host.
One hook, `pyrefly-check`, runs Pyrefly in a test service.

Summary of [Dependency cooldown](docs/architecture/dev-environment.md#dependency-cooldown) (open it only if you need a fact missing here): `uv` needs no install of its own: `prek exec uv-lock -- uv lock` writes the lock file.

```
docker compose run --rm docs-check                         # validate docs
docker compose run --rm docs check --optional-checks code  # also validate references in the code (if the project uses it)
docker compose run --rm docs list --status specified       # what's left to do
docker compose run --rm docs list --status changed         # what's left to redo
docker compose run --rm docs-build && docker compose up docs-serve   # site on http://127.0.0.1:8071
```

Summary of [Tests](docs/architecture/dev-environment.md#tests) (open it only if you need a fact missing here):

```
docker compose run --rm tests-py314 pytest <path>          # some tests; tests-py312 has the oldest Python and pytest
docker compose run --rm tests-py312 pyrefly check          # the type check
prek run --hook-stage manual --all-files                   # every hook, the type check and all tests on both versions
```

Tests are grouped by importance, and each new test carries the marker of its group: `main_case`, `side_case` or `rare_case` (their meanings: [`pyproject.toml`](pyproject.toml)).
In a test file, the tests of one group stand together below one comment line, such as `# ---- Main cases ----`.
When a change edits an older test without a group, move it into its group's section and give it the marker.

Coverage report: `.coverage-reports/coverage.xml`, written by the full suite on Python 3.14, `docker compose run --rm tests-py314` without a command of its own.

Status: the first release is built and not tagged yet.
`docker compose run --rm docs list --status specified` lists what is left of the first release.

## Agents and skills

- `spec-writer` agent — the spec outside the code: guides, architecture docs, `proposed` ADRs, external platform facts (no docstrings).

- `task-collector` agent — the task brief that starts a plan: the docs to build, acceptance criteria, ADRs, open questions, proposed defaults and a reading list (docs only, no code).

- `/new-doc` — scaffold a doc at the right mirrored path with valid front matter.

- `grammar-check` skill — before documents are handed to the user, run it on them.
