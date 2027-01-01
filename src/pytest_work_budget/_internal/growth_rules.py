"""The growth rules, which say how much a count may grow with the size of the input.

Docs: architecture/counting.md#work_growth
"""

from collections.abc import Mapping
from enum import StrEnum
from typing import assert_never


class GrowthRule(StrEnum):
    """How much a count may grow from the first size to a larger one."""

    CONSTANT = "constant"
    """The count does not grow."""

    PROPORTIONAL = "proportional"
    """The count grows no faster than in proportion to the size."""

    def compute_allowed_count(self, first_count: int, first_size: int, size: int) -> int:
        """Return the highest count that the rule allows at a size.

        Args:
            first_count: The count at the first size.
            first_size: The first and smallest size.
            size: The size to compute the allowed count for.
        """
        match self:
            case GrowthRule.CONSTANT:
                return first_count
            case GrowthRule.PROPORTIONAL:
                return first_count * size // first_size
            case _:
                assert_never(self)

    def describe_failed_growth(self, label: str, count_by_size: Mapping[int, int]) -> str | None:
        """Return the failure line of a counter that grew above this rule, or `None` when it kept the rule.

        The line is about the first size whose count is above the allowed one.

        Args:
            label: The label of the counter.
            count_by_size: The count at each size, in rising order of the sizes.
        """
        first_size, first_count = next(iter(count_by_size.items()))
        for size, count in count_by_size.items():
            allowed_count = self.compute_allowed_count(first_count, first_size, size)
            if count > allowed_count:
                counts_text = ", ".join(f"{count} at size {size}" for size, count in count_by_size.items())
                line = (
                    f"{label} grew from {first_count} to {count} between sizes {first_size} and {size}: "
                    f"{self} allows at most {allowed_count} at size {size}. Counts: {counts_text}."
                )
                if self is GrowthRule.PROPORTIONAL and first_count == 0:
                    line += " The count at the first size is 0, so pick a first size at which this work happens."
                return line
        return None
