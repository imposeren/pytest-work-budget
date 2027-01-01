# pytest-work-budget

A Python package for `pytest` tests that limits how much work code does, by counting calls and subprocesses instead of measuring time.

A test that measures time fails on a slow machine and passes on a fast one.
A test that counts work gives the same result everywhere, and its failure says what was done too often.

```python
from pytest_work_budget import CallsOf, SubprocessRuns, work_budget, work_growth


def test_status_starts_one_git(repo):
    with work_budget(SubprocessRuns("git") <= 1):
        read_status(repo)


@work_budget(CallsOf(parse_page) <= 1)
def test_page_is_parsed_once(page):
    render(page)


@work_growth(input_sizes=[5, 10, 20], constant=[SubprocessRuns("git")])
def test_build_starts_same_number_of_gits(measured_work, input_size, tmp_path):
    root = tmp_path / str(input_size)
    write_docs(root, count=input_size)
    with measured_work:
        build(root)
```

When `read_status` starts one `git` per file, the first test fails:

```text
git subprocess runs: counted 20, the budget allows at most 1.
```

## Install

The package is not on PyPI.
Install it from a release tag, for example with [uv](https://docs.astral.sh/uv/):

```
uv add --dev "pytest-work-budget @ git+https://github.com/imposeren/pytest-work-budget@v0.1.0"
```

It needs Python 3.12 or newer, `pytest` 8.4 or newer, and Linux.
It is tested up to Python 3.14.

## Use

- [Limit the work of a test](docs/guides/limit-the-work-of-a-test.md) shows how to write a budget.
- [Check how work grows](docs/guides/check-how-work-grows.md) shows how to run a test with several input sizes and compare the counts.
- [Write your own counter](docs/guides/write-your-own-counter.md) shows how to count another kind of work, such as SQL queries.

The docstrings of the public names have the exact rules, for example `help(work_budget)`.

SQL queries and HTTP requests have no built-in counter.
For SQL queries, there is also the package `pytest-queryguard`.
Tests that run at the same time in several threads of one process are not supported, because each would count the work of the others.
`pytest-xdist` is fine, because it uses separate processes.

Before its `v1.0.0`, any minor release of `pytest-work-budget` can break things without giving upgrade steps ([what each part of a version means](docs/architecture/versioning.md#what-each-part-means)).

## Contributing

This project is documentation-driven: [docs/](docs/index.md) and the docstrings are the spec.
It was created from [docs-driven-template](https://github.com/imposeren/docs-driven-template) with Copier.
The file `.copier-answers.yml` records the template version and the answers.

Set up your machine with [docs/guides/contributor-setup.md](docs/guides/contributor-setup.md).

## License

MIT, see [LICENSE](LICENSE).
