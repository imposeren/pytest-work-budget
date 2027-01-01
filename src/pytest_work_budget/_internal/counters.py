"""What a counter is, the tally it fills, and the limits that a test writes with it.

`==` between two counters makes a limit, so code of this package compares counters only with `is`.

Docs: architecture/counting.md#counters-tallies-and-limits
"""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field, replace
from numbers import Number
from typing import NoReturn, cast, override

from .number_checks import check_whole_number


class Tally:
    """The count of one counter while a counting block is open.

    A counting block is the block of a budget or a `with measured_work:` of a growth test.

    Docs: guides/write-your-own-counter.md
    """

    def __init__(self) -> None:
        """Start at a count of 0."""
        self._lock = threading.Lock()
        self._count = 0
        self._is_closed = False

    @property
    def count(self) -> int:
        """The units of work added so far."""
        return self._count

    def add(self, amount: int = 1) -> None:
        """Add units of work to the count, from any thread.

        Work added after the counting block closed is not counted.

        Args:
            amount: How many units, a whole number of 0 or more. It is not checked.
        """
        with self._lock:
            if not self._is_closed:
                self._count += amount

    def close(self) -> None:
        """Keep the count as it is from now on.

        The counting block calls this. A counter does not need to.
        """
        with self._lock:
            self._is_closed = True


class WorkCounter(ABC):
    """A counter of one kind of work, the base class of every counter.

    A subclass sets `label` and defines `counting`. It holds no count of its own, and must not define `==`: a dataclass
    needs `@dataclass(eq=False)`, and also `repr=False` to keep the printed form of this class.

    A test makes a `WorkLimit` with `counter <= allowed` or `counter == allowed`. The allowed count is one of these:

    - A whole number of 0 or more.
    - Another counter, which counts during the same block.
    - A calculated count, such as `2 * counter + 1`. A counter can be multiplied by whole numbers of 1 or more, and
      whole numbers of 0 or more can be added to it, on either side and any number of times. So `(counter + 3) * 2` is
      `2 * counter + 6`.

    `counter < allowed` makes the same limit as `<=` with an allowed count that is 1 lower: `counter < 9` is
    `counter <= 8`. So a number after `<` is 1 or more. With another counter, the allowed count can come out as -1, and
    the limit is then not met.

    The mirrored forms, such as `8 >= counter`, mean the same. What is refused:

    - A wrong number, such as `2.0` or `-1`, raises `ValueError` where it is written.
    - Every other comparison or arithmetic raises `TypeError`, such as `counter >= 8`, `counter > 8`, `counter - 1`,
      `counter / 2`, and the sum or product of two counters.
    - `==` with a value that is none of these is `False`, which `work_budget` refuses.

    Docs: guides/write-your-own-counter.md
    Docs: architecture/counting.md#counters-tallies-and-limits
    """

    label: str
    """What the counter counts, as a plural noun phrase, such as `SQL queries`."""

    @abstractmethod
    def counting(self, tally: Tally) -> AbstractContextManager[None]:
        """Return a context manager that counts work for as long as it is open.

        It is closed as after a normal end, also when an exception leaves the counting block. So the code after `yield`
        always runs, and never sees that exception.

        Args:
            tally: Where the counter adds each unit of work, or all of them once at the end.
        """

    def __le__(self, allowed_count: int | WorkCounter | CalculatedCount) -> WorkLimit:
        """Return the limit that the count is at most the allowed count.

        Args:
            allowed_count: A whole number, another counter, or a calculated count such as `2 * counter + 1`.

        Raises:
            ValueError: The allowed count is a number, but not a whole number of 0 or more.
        """
        return self._make_limit(allowed_count, is_exact=False)

    def __lt__(self, excluded_count: int | WorkCounter | CalculatedCount) -> WorkLimit:
        """Return the limit that the count is less than the excluded count.

        Args:
            excluded_count: The lowest count that is too high: a whole number, another counter, or a calculated count
                such as `2 * counter + 1`.

        Raises:
            ValueError: The excluded count is a number, but not a whole number of 1 or more.
        """
        if isinstance(excluded_count, Number):
            check_whole_number(excluded_count, 'The number after "<" in a limit', minimum=1)
            return WorkLimit(self, excluded_count - 1, is_exact=False)
        if isinstance(excluded_count, WorkCounter):
            excluded_count = CalculatedCount(excluded_count)
        if isinstance(excluded_count, CalculatedCount):
            allowed_count = replace(excluded_count, fixed_part=excluded_count.fixed_part - 1)
            return WorkLimit(self, allowed_count, is_exact=False)
        return NotImplemented

    # A limit in place of a `bool` breaks the promise of `object`, on purpose.
    def __eq__(self, allowed_count: object) -> WorkLimit:  # pyrefly: ignore[bad-override]
        """Return the limit that the count is exactly the allowed count.

        With a value that is no number, counter or calculated count, `==` is `False`.

        Args:
            allowed_count: A whole number, another counter, or a calculated count such as `2 * counter + 1`.

        Raises:
            ValueError: The allowed count is a number, but not a whole number of 0 or more.
        """
        return self._make_limit(allowed_count, is_exact=True)

    # A class that defines `==` loses its hash otherwise.
    __hash__ = object.__hash__

    def __mul__(self, factor: int) -> CalculatedCount:
        """Return the calculated count `factor * counter`.

        Args:
            factor: A whole number of 1 or more.

        Raises:
            ValueError: The factor is a number, but not a whole number of 1 or more.
        """
        # Called as a method, because `*` would name `CalculatedCount` in Python's own error.
        return CalculatedCount(self).__mul__(factor)

    __rmul__ = __mul__

    def __add__(self, fixed_part: int) -> CalculatedCount:
        """Return the calculated count `counter + fixed`.

        Args:
            fixed_part: A whole number of 0 or more.

        Raises:
            ValueError: The fixed part is a number, but not a whole number of 0 or more.
        """
        # Called as a method, for the same reason as in `__mul__`.
        return CalculatedCount(self).__add__(fixed_part)

    __radd__ = __add__

    def __repr__(self) -> str:
        """Return the class name with the label."""
        return f'{type(self).__name__}("{self.label}")'

    def _make_limit(self, allowed_count: object, *, is_exact: bool) -> WorkLimit:
        """Return the limit, or `NotImplemented` for a value that cannot be an allowed count.

        Args:
            allowed_count: The value on the other side of the comparison.
            is_exact: Whether the count must be exactly the allowed count, and not at most that.
        """
        if isinstance(allowed_count, WorkCounter):
            return WorkLimit(self, CalculatedCount(allowed_count), is_exact=is_exact)
        if isinstance(allowed_count, (Number, CalculatedCount)):
            # A number that is no `int` is refused by `WorkLimit` itself.
            return WorkLimit(self, cast("int | CalculatedCount", allowed_count), is_exact=is_exact)
        return NotImplemented


class AllowedCount(ABC):
    """An allowed count in the form that a limit is judged with, the same for a number and a calculated count."""

    @property
    @abstractmethod
    def counters(self) -> tuple[WorkCounter, ...]:
        """The counters whose counts are needed to work out the allowed count."""

    @abstractmethod
    def compute(self, counts: Sequence[int]) -> int:
        """Return the allowed count as a number.

        Args:
            counts: The counts of `counters`, in their order.
        """

    @abstractmethod
    def describe_calculation(self, counts: Sequence[int]) -> str | None:
        """Return how the allowed count was worked out, or `None` when nothing had to be worked out.

        Args:
            counts: The counts of `counters`, in their order.
        """


@dataclass(frozen=True, eq=False)
class FixedCount(AllowedCount):
    """An allowed count that is a number."""

    number: int

    def __post_init__(self) -> None:
        """Check the number."""
        check_whole_number(self.number, "The allowed count of a limit", minimum=0)

    @property
    @override
    def counters(self) -> tuple[WorkCounter, ...]:
        """No counter at all."""
        return ()

    @override
    def compute(self, counts: Sequence[int]) -> int:
        """Return the number itself."""
        return self.number

    @override
    def describe_calculation(self, counts: Sequence[int]) -> None:
        """Return `None`, because the number is given."""
        return


@dataclass(frozen=True, eq=False)
class CalculatedCount(AllowedCount):
    """An allowed count that is worked out as `factor * counter + fixed`.

    `*` and `+` with a number return a new calculated count. They check the number that the test wrote, because a wrong
    one can still give a valid result. Python refuses all other arithmetic, and leaves a comparison to the counter on
    the other side.
    """

    counter: WorkCounter
    factor: int = 1
    fixed_part: int = 0
    """The number added last, which is -1 or more.

    Only `<` with a counter or a calculated count makes it -1.
    """

    def __mul__(self, factor: int) -> CalculatedCount:
        """Return the calculated count with its factor and its fixed part multiplied.

        Args:
            factor: A whole number of 1 or more.

        Raises:
            ValueError: The factor is a number, but not a whole number of 1 or more.
        """
        if not isinstance(factor, Number):
            return NotImplemented
        check_whole_number(factor, "The factor of a counter", minimum=1)
        return replace(self, factor=self.factor * factor, fixed_part=self.fixed_part * factor)

    __rmul__ = __mul__

    def __add__(self, added_number: int) -> CalculatedCount:
        """Return the calculated count with a number added to its fixed part.

        Args:
            added_number: A whole number of 0 or more.

        Raises:
            ValueError: The added number is a number, but not a whole number of 0 or more.
        """
        if not isinstance(added_number, Number):
            return NotImplemented
        check_whole_number(added_number, "The fixed part added to a counter", minimum=0)
        return replace(self, fixed_part=self.fixed_part + added_number)

    __radd__ = __add__

    @property
    @override
    def counters(self) -> tuple[WorkCounter, ...]:
        """The one counter of the calculation."""
        return (self.counter,)

    @override
    def compute(self, counts: Sequence[int]) -> int:
        """Return the result of the calculation.

        Args:
            counts: The count of `counter`, alone.
        """
        (other_count,) = counts
        return self.factor * other_count + self.fixed_part

    @override
    def describe_calculation(self, counts: Sequence[int]) -> str:
        """Return the formula with the counter in it, and the count of the counter.

        A factor of 1 and a fixed part of 0 are left out. Without both, only the counter is named.

        Args:
            counts: The count of `counter`, alone.
        """
        (other_count,) = counts
        if self.factor == 1 and self.fixed_part == 0:
            return f"as counted by `{self.counter!r}`"
        factor_text = "" if self.factor == 1 else f"{self.factor} * "
        sign = "-" if self.fixed_part < 0 else "+"
        fixed_text = "" if self.fixed_part == 0 else f" {sign} {abs(self.fixed_part)}"
        return f"`{factor_text}{self.counter!r}{fixed_text}`, with a count of {other_count}"


@dataclass(frozen=True, eq=False)
class WorkLimit:
    """A counter with its allowed count, which `work_budget` takes.

    A test makes one with `counter <= allowed`, `counter < allowed` or `counter == allowed`, as `WorkCounter` describes.
    It raises `TypeError` when it is used as yes or no.
    """

    counter: WorkCounter
    """The counter whose count is limited."""

    allowed_count: int | CalculatedCount
    """The allowed count as a number or a calculation.

    Another counter alone is a calculated count with the factor 1 and the fixed part 0. A limit made with `<` holds the
    allowed count of the same limit with `<=`: the number or the fixed part is 1 lower than the written one.
    """

    is_exact: bool
    """Whether the count must be exactly the allowed count, and not at most that."""

    # `allowed_count` in the one form that the judging uses, so that nothing else asks which kind it is.
    _allowance: AllowedCount = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """Check an allowed count that is a number."""
        allowance = (
            self.allowed_count if isinstance(self.allowed_count, CalculatedCount) else FixedCount(self.allowed_count)
        )
        # The only way to set an attribute of a frozen object.
        object.__setattr__(self, "_allowance", allowance)

    @property
    def counters(self) -> tuple[WorkCounter, ...]:
        """The counters that must run to judge the limit: the limited one, then the one of its allowed count if any."""
        return (self.counter, *self._allowance.counters)

    def compute_allowed_count(self, counts: Sequence[int]) -> int:
        """Return the allowed count as a number.

        Args:
            counts: The counts of `counters`, in their order: first the count of the limited counter, then the one of
                the counter in the allowed count if any.
        """
        _, *other_counts = counts
        return self._allowance.compute(other_counts)

    def __bool__(self) -> NoReturn:
        """Refuse to be used as yes or no.

        Without this, `assert counter <= 8` would always pass.

        Raises:
            TypeError: Always.
        """
        raise TypeError(
            f"A limit is not a yes or no, but {self!r} was used as one. "
            'Give each limit to work_budget on its own, such as "work_budget(counter <= 8)".'
        )
