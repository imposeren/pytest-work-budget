"""The limits that a test writes with a counter.

Docs: architecture/counting.md#counters-tallies-and-limits
"""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from event_counter import EventCounter

from pytest_work_budget import WorkLimit
from pytest_work_budget._internal.counters import CalculatedCount

# The counters of the limits under test.
parses = EventCounter("parses")
reads = EventCounter("reads")
# For what a type checker refuses already.
untyped_parse_counter: Any = parses
untyped_read_counter: Any = reads


# ---- Main cases ----


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("limit", "allowed_count", "is_exact"),
    [
        pytest.param(parses <= 8, 8, False, id="at most"),
        pytest.param(parses <= 0, 0, False, id="at most 0"),
        pytest.param(8 >= parses, 8, False, id="at most, mirrored"),
        pytest.param(parses < 9, 8, False, id="less than"),
        pytest.param(parses < 1, 0, False, id="less than 1"),
        pytest.param(9 > parses, 8, False, id="less than, mirrored"),
        pytest.param(parses == 8, 8, True, id="exactly"),
        pytest.param(parses == 0, 0, True, id="exactly 0"),
        pytest.param(8 == parses, 8, True, id="exactly, mirrored"),
    ],
)
def test_comparison_with_number_makes_limit(limit: WorkLimit, allowed_count: int, is_exact: bool):
    assert limit.counter is parses
    assert limit.allowed_count == allowed_count
    assert limit.is_exact is is_exact


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("limit", "factor", "fixed_part", "is_exact"),
    [
        pytest.param(parses <= reads, 1, 0, False, id="counter"),
        pytest.param(reads >= parses, 1, 0, False, id="counter, mirrored"),
        pytest.param(parses == reads, 1, 0, True, id="exact counter"),
        pytest.param(parses <= 7 * reads + 3, 7, 3, False, id="factor and fixed"),
        pytest.param(parses <= reads * 7 + 3, 7, 3, False, id="factor on the right"),
        pytest.param(parses <= 3 + 7 * reads, 7, 3, False, id="fixed on the left"),
        pytest.param(7 * reads + 3 >= parses, 7, 3, False, id="factor and fixed, mirrored"),
        pytest.param(parses <= 7 * reads, 7, 0, False, id="factor alone"),
        pytest.param(parses <= reads + 3, 1, 3, False, id="fixed alone"),
        pytest.param(parses <= 3 + reads, 1, 3, False, id="fixed alone on the left"),
        pytest.param(parses <= 1 * reads + 0, 1, 0, False, id="lowest numbers"),
        pytest.param(parses <= (reads + 3) * 2, 2, 6, False, id="factor after a fixed part"),
        pytest.param(parses <= 2 * (3 + reads), 2, 6, False, id="factor after a fixed part, on the left"),
        pytest.param(parses <= 2 * reads * 3, 6, 0, False, id="two factors"),
        pytest.param(parses <= 2 * reads + 1 + 3, 2, 4, False, id="two fixed parts"),
        pytest.param(parses <= 1 + (reads + 3), 1, 4, False, id="two fixed parts without a factor"),
        pytest.param(parses <= ((reads + 1) * 2 + 3) * 4, 8, 20, False, id="factors and fixed parts in turn"),
        pytest.param(parses < reads, 1, -1, False, id="less than counter"),
        pytest.param(reads > parses, 1, -1, False, id="less than counter, mirrored"),
        pytest.param(parses < 2 * reads + 3, 2, 2, False, id="less than factor and fixed"),
        pytest.param(2 * reads > parses, 2, -1, False, id="less than factor alone, mirrored"),
        pytest.param(parses == 2 * reads + 1, 2, 1, True, id="exact factor and fixed"),
        pytest.param(2 * reads + 1 == parses, 2, 1, True, id="exact factor and fixed, mirrored"),
    ],
)
def test_comparison_with_other_counter_makes_limit(limit: WorkLimit, factor: int, fixed_part: int, is_exact: bool):
    assert limit.counter is parses
    assert isinstance(limit.allowed_count, CalculatedCount)
    assert limit.allowed_count.counter is reads
    assert limit.allowed_count.factor == factor
    assert limit.allowed_count.fixed_part == fixed_part
    assert limit.is_exact is is_exact


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("use_as_yes_or_no", "printed_limit"),
    [
        pytest.param(
            lambda: bool(parses <= 8),
            'WorkLimit(counter=EventCounter("parses"), allowed_count=8, is_exact=False)',
            id="bool",
        ),
        pytest.param(
            lambda: parses <= reads <= 8,
            'WorkLimit(counter=EventCounter("parses"), '
            'allowed_count=CalculatedCount(counter=EventCounter("reads"), factor=1, fixed_part=0), is_exact=False)',
            id="chained",
        ),
        pytest.param(
            lambda: parses != 8,
            'WorkLimit(counter=EventCounter("parses"), allowed_count=8, is_exact=True)',
            id="not equal",
        ),
    ],
)
def test_limit_used_as_yes_or_no_is_refused(use_as_yes_or_no: Callable[[], object], printed_limit: str):
    with pytest.raises(TypeError) as error_info:
        use_as_yes_or_no()

    assert str(error_info.value) == (
        f"A limit is not a yes or no, but {printed_limit} was used as one. "
        'Give each limit to work_budget on its own, such as "work_budget(counter <= 8)".'
    )


@pytest.mark.main_case
def test_counter_is_hashable():
    assert len({parses, reads, parses}) == 2


# ---- Side cases ----


@pytest.mark.side_case
@pytest.mark.parametrize(
    ("write_limit", "message"),
    [
        pytest.param(
            lambda: untyped_parse_counter <= -1,
            "The allowed count of a limit must be a whole number (an int) of 0 or more, but got -1.",
            id="negative allowed count",
        ),
        pytest.param(
            lambda: untyped_parse_counter <= 2.0,
            "The allowed count of a limit must be a whole number (an int) of 0 or more, but got 2.0.",
            id="whole float",
        ),
        pytest.param(
            lambda: untyped_parse_counter == 2.0,
            "The allowed count of a limit must be a whole number (an int) of 0 or more, but got 2.0.",
            id="whole float with ==",
        ),
        pytest.param(
            lambda: untyped_parse_counter == Decimal(2),
            "The allowed count of a limit must be a whole number (an int) of 0 or more, but got Decimal('2').",
            id="number of another type",
        ),
        pytest.param(
            lambda: untyped_parse_counter < 0,
            'The number after "<" in a limit must be a whole number (an int) of 1 or more, but got 0.',
            id="less than 0",
        ),
        pytest.param(
            lambda: untyped_parse_counter < 2.5,
            'The number after "<" in a limit must be a whole number (an int) of 1 or more, but got 2.5.',
            id="less than a fraction",
        ),
        pytest.param(
            lambda: 0 * untyped_read_counter,
            "The factor of a counter must be a whole number (an int) of 1 or more, but got 0.",
            id="factor 0",
        ),
        pytest.param(
            lambda: untyped_read_counter * 1.5,
            "The factor of a counter must be a whole number (an int) of 1 or more, but got 1.5.",
            id="fractional factor",
        ),
        pytest.param(
            lambda: untyped_read_counter + -1,
            "The fixed part added to a counter must be a whole number (an int) of 0 or more, but got -1.",
            id="negative fixed part",
        ),
        pytest.param(
            lambda: 2 * untyped_read_counter + 0.5,
            "The fixed part added to a counter must be a whole number (an int) of 0 or more, but got 0.5.",
            id="fractional fixed part after a factor",
        ),
        # The number is checked where it is written, also when the result would be a valid calculation.
        pytest.param(
            lambda: untyped_read_counter + 3 + (-1),
            "The fixed part added to a counter must be a whole number (an int) of 0 or more, but got -1.",
            id="negative second fixed part",
        ),
        pytest.param(
            lambda: (untyped_read_counter + 3) * 0,
            "The factor of a counter must be a whole number (an int) of 1 or more, but got 0.",
            id="factor 0 after a fixed part",
        ),
    ],
)
def test_wrong_number_is_refused(write_limit: Callable[[], object], message: str):
    with pytest.raises(ValueError) as error_info:
        write_limit()

    assert str(error_info.value) == message


@pytest.mark.side_case
@pytest.mark.parametrize(
    "write_limit",
    [
        pytest.param(lambda: untyped_parse_counter > 8, id="counter > number"),
        pytest.param(lambda: untyped_parse_counter >= 8, id="counter >= number"),
        pytest.param(lambda: 0 <= untyped_parse_counter, id="number <= counter"),
        pytest.param(lambda: 0 < untyped_parse_counter, id="number < counter"),
        pytest.param(lambda: untyped_parse_counter <= "8", id="counter <= text"),
        pytest.param(lambda: untyped_parse_counter < "8", id="counter < text"),
        pytest.param(lambda: 2 * untyped_parse_counter <= untyped_read_counter, id="calculated count <= counter"),
        pytest.param(lambda: 2 * untyped_parse_counter <= 8, id="calculated count <= number"),
        pytest.param(lambda: 2 * untyped_parse_counter < untyped_read_counter, id="calculated count < counter"),
        pytest.param(lambda: untyped_parse_counter + untyped_read_counter, id="sum of counters"),
        pytest.param(
            lambda: untyped_parse_counter + 2 * untyped_read_counter, id="sum of counter and calculated count"
        ),
        pytest.param(lambda: untyped_parse_counter * untyped_read_counter, id="product of counters"),
        pytest.param(lambda: untyped_parse_counter - 1, id="subtraction"),
        pytest.param(lambda: 2 * untyped_parse_counter - 1, id="subtraction after a factor"),
        pytest.param(lambda: 2 * untyped_parse_counter / 2, id="division"),
        pytest.param(lambda: 2 * untyped_parse_counter + "8", id="sum of calculated count and text"),
        pytest.param(lambda: 2 * untyped_parse_counter * untyped_read_counter, id="product with a calculated count"),
    ],
)
def test_other_comparison_or_arithmetic_is_refused(write_limit: Callable[[], object]):
    with pytest.raises(TypeError, match="not supported between instances|unsupported operand type"):
        write_limit()


@pytest.mark.side_case
@pytest.mark.parametrize(
    "result",
    [
        pytest.param(parses == "8", id="counter and text"),
        pytest.param(parses == None, id="counter and None"),  # noqa: E711
        pytest.param(2 * parses == 8, id="calculated count and number"),
        pytest.param(2 * parses == 2 * parses, id="two calculated counts"),
    ],
)
def test_equality_with_other_value_is_false(result: object):
    assert result is False
