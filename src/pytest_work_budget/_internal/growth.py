"""Growth tests, which run a test once per size and judge how its counts grow.

Docs: architecture/counting.md#work_growth
"""

from collections.abc import Awaitable, Callable, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import pairwise
from types import TracebackType
from typing import Any

import pytest

from .counters import WorkCounter
from .counting_block import CountingBlock
from .decorated_tests import TestWrapperMaker
from .growth_rules import GrowthRule
from .number_checks import check_whole_number

type CountsBySize = dict[int, tuple[int, ...]]
"""The counts of a growth test at each size, in the order of the sizes.

Each tuple holds one count per counter, in the order of `GrowthCheck.counter_rule_pairs`.
"""


class MeasuredWork:
    """The `measured_work` argument of a growth test, which counts while its `with measured_work:` is open.

    It may be opened again after it closed. Its counts add up over all its blocks at one size.

    Docs: guides/check-how-work-grows.md
    """

    _blocks: list[CountingBlock]
    _is_open: bool
    _counters: Sequence[WorkCounter]

    def __init__(self, counters: Sequence[WorkCounter]) -> None:
        """Prepare the measuring at one size.

        `work_growth` does this, not a test.

        Args:
            counters: The counters that run in each block.
        """
        self._counters = counters
        self._blocks = []
        self._is_open = False

    def __enter__(self) -> None:
        """Start to count.

        Raises:
            RuntimeError: The object is open already.
        """
        if self._is_open:
            raise RuntimeError(
                'The "measured_work" object of work_growth is already open, and opening it again would count its work '
                'twice. Close its "with measured_work:" block first.'
            )
        block = CountingBlock(self._counters)
        block.__enter__()
        self._blocks.append(block)
        self._is_open = True

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop to count, and keep the counts so far."""
        self._is_open = False
        self._blocks[-1].__exit__(exc_type, exc_value, traceback)

    @property
    def _was_opened(self) -> bool:
        """Whether the test ever entered `with measured_work:`."""
        return bool(self._blocks)

    @property
    def _counts(self) -> tuple[int, ...]:
        """The count of each counter over all blocks, in the order of the counters."""
        return tuple(map(sum, zip(*(block.counts for block in self._blocks), strict=True)))


def work_growth(
    *,
    input_sizes: Sequence[int],
    constant: Sequence[WorkCounter] = (),
    proportional: Sequence[WorkCounter] = (),
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Return a decorator that runs a test once per size and fails it when a count grows faster than allowed.

    The test gets two arguments by keyword: `input_size`, and `measured_work`, a new `MeasuredWork` for each size. It
    marks what is counted with `with measured_work:`.

    - All sizes run in the order given inside one `pytest` test, so they share its fixtures.
    - A test that raises, fails or skips at one size ends there, and the report names the size.
    - The test fails when it never entered `with measured_work:` at some size.
    - After the last size, a counter fails when it counted 0 at every size, because nothing was checked.
    - Otherwise it fails when its count at any size is above what its list allows, compared with the first size.

    It treats async tests, fixtures and test classes as `work_budget` does, and refuses the same targets.

    Args:
        input_sizes: Two or more whole numbers of 1 or more, in rising order.
        constant: The counters whose count must not rise above the first count.
        proportional: The counters whose count may grow as fast as the size: up to
            `first_count * input_size / first_input_size`, rounded down.

    Raises:
        TypeError: Something in `constant` or `proportional` is not a counter.
        ValueError: The sizes are too few, not whole numbers of 1 or more, or not in rising order. Or there is no
            counter, or one stands twice in the two lists.

    Docs: guides/check-how-work-grows.md
    Docs: architecture/counting.md#work_growth
    """
    checked_input_sizes = tuple(input_sizes)
    counter_rule_pairs = (
        *((counter, GrowthRule.CONSTANT) for counter in constant),
        *((counter, GrowthRule.PROPORTIONAL) for counter in proportional),
    )
    growth_check = GrowthCheck(checked_input_sizes, counter_rule_pairs)

    def decorate(test: Callable[..., Any]) -> Callable[..., Any]:
        wrapper_maker = TestWrapperMaker(
            run=growth_check.run,
            run_async=growth_check.run_async,
            decorator_name="work_growth",
            supplied_names=("measured_work", "input_size"),
        )
        return wrapper_maker.wrap(test)

    return decorate


@dataclass(frozen=True, eq=False)
class GrowthCheck:
    """The arguments of one `work_growth`, and the runs of its test.

    It holds no counts, so the calls of the test for several parameter sets do not mix.

    Docs: architecture/counting.md#work_growth
    """

    input_sizes: tuple[int, ...]
    counter_rule_pairs: tuple[tuple[WorkCounter, GrowthRule], ...]
    """Each counter with its growth rule, in the order they are judged."""

    def __post_init__(self) -> None:
        """Check what the test wrote."""
        self.check_sizes(self.input_sizes)
        self.check_counters([counter for counter, _ in self.counter_rule_pairs])

    def run(self, call_test: Callable[..., Any]) -> Any:
        """Run a sync test at every size, judge it, and return what it returned at the last size.

        Args:
            call_test: Calls the test with the arguments of `pytest` already filled in.
        """
        all_counts_by_size: CountsBySize = {}
        result = None
        for size in self.input_sizes:
            with self.measure_work_at_size(size, all_counts_by_size) as measured_work:
                result = call_test(measured_work=measured_work, input_size=size)
        self.judge(all_counts_by_size)
        return result

    async def run_async(self, call_test: Callable[..., Awaitable[Any]]) -> Any:
        """Run an `async def` test at every size, judge it, and return what it returned at the last size.

        Args:
            call_test: Calls the test with the arguments of `pytest` already filled in, and returns what to await.
        """
        all_counts_by_size: CountsBySize = {}
        result = None
        for size in self.input_sizes:
            with self.measure_work_at_size(size, all_counts_by_size) as measured_work:
                result = await call_test(measured_work=measured_work, input_size=size)
        self.judge(all_counts_by_size)
        return result

    @contextmanager
    def measure_work_at_size(self, size: int, all_counts_by_size: CountsBySize) -> Generator[MeasuredWork]:
        """Return a context manager around the test's run at one size, which gives the `measured_work` of that run.

        It fails the test when the run never entered `with measured_work:`.

        Args:
            size: The size of the run.
            all_counts_by_size: Where the counts of the run are added.
        """
        measured_work = MeasuredWork([counter for counter, _ in self.counter_rule_pairs])
        try:
            yield measured_work
        except BaseException as error:
            self.add_line(error, f"work_growth: the test stopped at size {size}.")
            raise
        if not measured_work._was_opened:
            pytest.fail(f'work_growth: the test never entered "with measured_work:" at size {size}.', pytrace=False)
        all_counts_by_size[size] = measured_work._counts

    def judge(self, all_counts_by_size: CountsBySize) -> None:
        """Fail the test when a counter counted nothing at every size, or grew above its rule.

        Args:
            all_counts_by_size: The counts at all sizes.
        """
        failure_lines: list[str] = []
        for index, (counter, rule) in enumerate(self.counter_rule_pairs):
            count_by_size = {size: counts[index] for size, counts in all_counts_by_size.items()}
            if not any(count_by_size.values()):
                failure_lines.append(
                    f"{counter.label}: counted 0 at every size, so nothing was checked. "
                    'To check that work never happens, use a work_budget limit of "<= 0".'
                )
            elif failure_line := rule.describe_failed_growth(counter.label, count_by_size):
                failure_lines.append(failure_line)
        if failure_lines:
            pytest.fail("\n".join(failure_lines), pytrace=False)

    @staticmethod
    def check_sizes(sizes: Sequence[int]) -> None:
        """Check the sizes that a test wrote.

        Args:
            sizes: The sizes. A test can write something else than whole numbers here, against the type.

        Raises:
            ValueError: The sizes are too few, not whole numbers of 1 or more, or not in rising order.
        """
        for size in sizes:
            check_whole_number(size, "Each input size of work_growth", minimum=1)
        if len(sizes) < 2 or any(size >= next_size for size, next_size in pairwise(sizes)):
            raise ValueError(
                f"The input sizes of work_growth must be two or more numbers in rising order, but got {sizes!r}."
            )

    @staticmethod
    def check_counters(counters: Sequence[WorkCounter]) -> None:
        """Check the counters of both lists that a test wrote.

        Args:
            counters: The counters. A test can write something else here, against the type.

        Raises:
            TypeError: Something is not a counter.
            ValueError: There is no counter, or one stands there twice.
        """
        expectation = 'work_growth takes counters such as SubprocessRuns("git") in "constant" and "proportional"'
        if not counters:
            raise ValueError(f"{expectation}, but got none.")
        for index, counter in enumerate(counters):
            if not isinstance(counter, WorkCounter):
                raise TypeError(f"{expectation}, but got {counter!r}.")
            if any(counter is earlier_counter for earlier_counter in counters[:index]):
                raise ValueError(f"{expectation}, each counter object only once, but got {counter!r} twice.")

    @staticmethod
    def add_line(error: BaseException, line: str) -> None:
        """Add a line to an exception that is leaving a test, where `pytest` prints it.

        Args:
            error: The exception, which is changed in place.
            line: The line to add.

        Docs: architecture/counting.md#the-line-with-the-size
        """
        if isinstance(error, pytest.fail.Exception) and not error.pytrace:
            # `pytest` prints only the message of such a failure and leaves notes out.
            error.msg = f"{error.msg}\n{line}" if error.msg else line
        else:
            error.add_note(line)
