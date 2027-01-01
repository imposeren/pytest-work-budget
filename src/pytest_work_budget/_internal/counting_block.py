"""The counting block, which runs counters while a part of a test runs.

Docs: architecture/counting.md#the-counting-block
"""

from collections.abc import Sequence
from contextlib import ExitStack
from types import TracebackType
from typing import Self

from .counters import Tally, WorkCounter


class CountingBlock:
    """One stretch of a test during which counters run, each with a tally of its own.

    A block is opened once. Whoever counts again makes a new one.
    """

    # The callbacks that stop the running counters and close their tallies. The last one added runs first.
    counter_stops: ExitStack[bool | None]
    tallies: tuple[Tally, ...]
    counters: Sequence[WorkCounter]

    def __init__(self, counters: Sequence[WorkCounter]) -> None:
        """Prepare the block without starting a counter.

        Args:
            counters: The counters in the order they start. The same counter may stand here more than once.
        """
        self.counters = counters
        self.tallies = tuple(Tally() for _ in counters)
        self.counter_stops = ExitStack[bool | None]()

    @property
    def counts(self) -> tuple[int, ...]:
        """The count of each counter, in the order of the counters."""
        return tuple(tally.count for tally in self.tallies)

    def __enter__(self) -> Self:
        """Start the counters in their order.

        When one cannot start, those started before it are stopped and its error goes through.
        """
        with ExitStack[bool | None]() as pending_stops:
            for counter, tally in zip(self.counters, self.tallies, strict=True):
                # Runs after the counter has stopped, because a counter may add its work only then.
                pending_stops.callback(tally.close)
                manager = counter.counting(tally)
                manager.__enter__()
                # As after a normal end, so that a counter neither sees nor swallows the block's exception.
                pending_stops.callback(manager.__exit__, None, None, None)
            # All counters run. Taking the stops out keeps the end of this `with` from running them.
            self.counter_stops = pending_stops.pop_all()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop the counters in reverse order.

        All of them are stopped, also when one raises. Its error then goes through, with an exception that was already
        leaving the block as its context.
        """
        self.counter_stops.__exit__(exc_type, exc_value, traceback)
