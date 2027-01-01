"""A counter whose work a test does by hand, for tests of what is built on counters.

The sample tests that run through `pytester` import it too.
"""

from collections.abc import Generator
from contextlib import contextmanager

from pytest_work_budget import Tally, WorkCounter


class EventCounter(WorkCounter):
    """Counts the events that a test records, in all blocks that are or were open.

    It adds to the tallies of closed blocks too, because ignoring that work is up to the tally.
    """

    def __init__(self, label: str) -> None:
        self.label = label
        self.tallies: list[Tally] = []

    @contextmanager
    def counting(self, tally: Tally) -> Generator[None]:
        self.tallies.append(tally)
        yield

    def record_events(self, amount: int = 1) -> None:
        for tally in self.tallies:
            tally.add(amount)
