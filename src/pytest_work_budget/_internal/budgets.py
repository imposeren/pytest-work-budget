"""Budgets, which limit the work of a block or of a whole test.

Docs: architecture/counting.md#work_budget
"""

from collections.abc import Awaitable, Callable, Sequence
from itertools import chain, islice
from types import TracebackType
from typing import Any

import pytest

from .counters import WorkLimit
from .counting_block import CountingBlock
from .decorated_tests import TestWrapperMaker


# Lower case like `contextlib.suppress`, because a test reads it as a word after `with` or `@`.
class work_budget:  # noqa: N801
    """A budget: limits on the work of a `with` block, or of a whole test as its decorator.

    Every limit is judged when the block or the test ends, unless an exception leaves it. The test fails when a limit
    is not met, with one line per such limit.

    - The work of all threads and async tasks of the process counts.
    - Each entry and each call of the test counts from 0. Budgets can be nested, and each counts for itself.
    - One budget object must not be entered from several threads or async tasks at the same time. Nothing checks this.

    As a decorator:

    - It counts the body of the test, without its fixtures.
    - The test keeps its name, attributes and signature, so fixtures, marks and test classes work as before.
    - An `async def` test is judged when its awaited body has ended.

    Docs: guides/limit-the-work-of-a-test.md
    Docs: architecture/counting.md#work_budget
    """

    _open_blocks: list[CountingBlock]
    _limits: tuple[WorkLimit, ...]

    def __init__(self, *limits: WorkLimit) -> None:
        """Make a budget of one or more limits.

        Args:
            limits: Limits such as `counter <= 8` or `counter == 1`.

        Raises:
            TypeError: An argument is not a limit.
            ValueError: There is no limit at all.
        """
        expectation = 'work_budget takes limits such as "counter <= 8" or "counter == 1"'
        if not limits:
            raise ValueError(f"{expectation}, but got none.")
        for limit in limits:
            if not isinstance(limit, WorkLimit):
                raise TypeError(f"{expectation}, but got {limit!r}.")
        self._limits = limits
        self._open_blocks = []

    def __enter__(self) -> None:
        """Start to count, in a block of its own also when the budget is open already."""
        block = self._make_block()
        block.__enter__()
        self._open_blocks.append(block)

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop to count in the newest open block, and judge the limits when no exception is leaving it."""
        __tracebackhide__ = True
        block = self._open_blocks.pop()
        block.__exit__(exc_type, exc_value, traceback)
        if exc_type is None:
            self._judge(block, pytrace=True)

    def __call__[**P, R](self, test: Callable[P, R]) -> Callable[P, R]:
        """Return the test with this budget around its body.

        Args:
            test: The test function, or the static or class method that holds it.

        Raises:
            TypeError: The target is a class, a generator function or an async generator function. The returned test
                raises it too, when a test that is no `async def` function returns something to await.
        """
        return TestWrapperMaker(run=self._run, run_async=self._run_async, decorator_name="work_budget").wrap(test)

    def _run(self, call_test: Callable[..., Any]) -> Any:
        """Run one call of a sync test and judge it.

        Args:
            call_test: Calls the test with its arguments already filled in.
        """
        with self._make_block() as block:
            result = call_test()
        # A traceback would show only frames of this package.
        self._judge(block, pytrace=False)
        return result

    async def _run_async(self, call_test: Callable[..., Awaitable[Any]]) -> Any:
        """Run one call of an `async def` test to its end and judge it.

        Args:
            call_test: Calls the test with its arguments already filled in, and returns what to await.
        """
        with self._make_block() as block:
            result = await call_test()
        self._judge(block, pytrace=False)
        return result

    def _make_block(self) -> CountingBlock:
        """Return a new block with the counters of all limits, still closed."""
        return CountingBlock(list(chain.from_iterable(limit.counters for limit in self._limits)))

    def _judge(self, block: CountingBlock, *, pytrace: bool) -> None:
        """Fail the test when the counts of a closed block do not meet every limit.

        Args:
            block: The block, made by `_make_block`.
            pytrace: Whether `pytest` shows a traceback with the failure.
        """
        __tracebackhide__ = True
        # By position and not by counter, because one counter may stand in the block more than once.
        remaining_counts = iter(block.counts)
        failure_lines: list[str] = []
        for limit in self._limits:
            counts = tuple(islice(remaining_counts, len(limit.counters)))
            # The first counter of a limit is the limited one.
            count = counts[0]
            allowed_count = limit.compute_allowed_count(counts)
            is_met = count == allowed_count if limit.is_exact else count <= allowed_count
            if not is_met:
                failure_lines.append(self._describe_unmet_limit(limit, counts))
        if failure_lines:
            pytest.fail("\n".join(failure_lines), pytrace=pytrace)

    @staticmethod
    def _describe_unmet_limit(limit: WorkLimit, counts: Sequence[int]) -> str:
        """Return the failure line of one limit.

        Args:
            limit: The limit.
            counts: The counts of `limit.counters`, in their order: first the count of the limited counter, then the
                one of the counter in the allowed count if any.
        """
        count, *other_counts = counts
        demand = "asks for exactly" if limit.is_exact else "allows at most"
        calculation = limit._allowance.describe_calculation(other_counts)
        calculation_text = "" if calculation is None else f" ({calculation})"
        return (
            f"{limit.counter.label}: counted {count}, "
            f"the budget {demand} {limit.compute_allowed_count(counts)}{calculation_text}."
        )
