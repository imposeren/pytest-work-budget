"""A counter that a user of the package writes, for a kind of work that no built-in counter counts.

Docs: guides/write-your-own-counter.md
"""

import sqlite3
from collections.abc import Generator
from contextlib import closing, contextmanager
from dataclasses import dataclass

import pytest

from pytest_work_budget import Tally, WorkCounter, work_budget


# The example of the guide, kept as the guide shows it. A change here goes into the guide too.
class SqlStatements(WorkCounter):
    label = "SQL statements"

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    @contextmanager
    def counting(self, tally: Tally) -> Generator[None]:
        self.connection.set_trace_callback(lambda statement: tally.add())
        yield
        self.connection.set_trace_callback(None)


@dataclass
class PlainDataclassCounter(WorkCounter):
    label: str

    @contextmanager
    def counting(self, tally: Tally) -> Generator[None]:
        yield


# ---- Main cases ----


@pytest.mark.main_case
def test_counter_from_guide_counts_statements_inside_budget():
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("CREATE TABLE users (name TEXT)")

        with pytest.raises(pytest.fail.Exception) as error_info, work_budget(SqlStatements(connection) <= 1):
            for name in ("Ann", "Bob", "Eve"):
                connection.execute("SELECT name FROM users WHERE name = ?", (name,))

        connection.execute("SELECT name FROM users")

    assert str(error_info.value) == "SQL statements: counted 3, the budget allows at most 1."


# ---- Side cases ----


@pytest.mark.side_case
def test_counter_with_own_equality_is_refused():
    # `@dataclass` without `eq=False` replaces the `==` that makes limits, and the budget would check nothing.
    with pytest.raises(TypeError) as error_info:
        work_budget(PlainDataclassCounter("pages") == 1)

    assert str(error_info.value) == (
        'work_budget takes limits such as "counter <= 8" or "counter == 1", but got False.'
    )
