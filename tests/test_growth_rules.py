"""The growth rules and the failure line of a counter that grew above its rule.

Docs: architecture/counting.md#work_growth
"""

import pytest

from pytest_work_budget._internal.growth_rules import GrowthRule

# ---- Main cases ----


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("rule", "count_by_size", "allowed_count"),
    [
        pytest.param(GrowthRule.CONSTANT, {5: 8, 20: 8}, 8, id="constant, same count"),
        pytest.param(GrowthRule.CONSTANT, {5: 8, 20: 3}, 8, id="constant, falling count"),
        pytest.param(GrowthRule.CONSTANT, {5: 0, 20: 0}, 0, id="constant, nothing"),
        pytest.param(GrowthRule.PROPORTIONAL, {5: 5, 20: 3}, 20, id="proportional, falling count"),
        pytest.param(GrowthRule.PROPORTIONAL, {5: 0, 20: 0}, 0, id="proportional, nothing"),
        pytest.param(GrowthRule.PROPORTIONAL, {5: 13, 20: 28}, 52, id="fixed part"),
        pytest.param(GrowthRule.PROPORTIONAL, {5: 125, 20: 500}, 500, id="large fixed part hides growth"),
        # Eight times as much work between sizes 10 and 20, but each size is compared with the first one only.
        pytest.param(GrowthRule.PROPORTIONAL, {5: 10, 10: 5, 20: 40}, 40, id="steep rise after a fall"),
    ],
)
def test_growth_within_rule_passes(rule: GrowthRule, count_by_size: dict[int, int], allowed_count: int):
    first_size, *_, last_size = count_by_size

    computed_count = rule.compute_allowed_count(count_by_size[first_size], first_size, last_size)
    failure_line = rule.describe_failed_growth("builds", count_by_size)

    assert computed_count == allowed_count
    assert failure_line is None


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("rule", "count_by_size", "line"),
    [
        pytest.param(
            GrowthRule.CONSTANT,
            {5: 8, 10: 13, 20: 23},
            "builds grew from 8 to 13 between sizes 5 and 10: constant allows at most 8 at size 10. "
            "Counts: 8 at size 5, 13 at size 10, 23 at size 20.",
            id="constant, first size above it is named",
        ),
        pytest.param(
            GrowthRule.CONSTANT,
            {5: 8, 10: 9, 20: 8},
            "builds grew from 8 to 9 between sizes 5 and 10: constant allows at most 8 at size 10. "
            "Counts: 8 at size 5, 9 at size 10, 8 at size 20.",
            id="constant, only in the middle",
        ),
        pytest.param(
            GrowthRule.CONSTANT,
            {5: 0, 20: 3},
            "builds grew from 0 to 3 between sizes 5 and 20: constant allows at most 0 at size 20. "
            "Counts: 0 at size 5, 3 at size 20.",
            id="constant, nothing at first size",
        ),
        pytest.param(
            GrowthRule.PROPORTIONAL,
            {5: 0, 20: 3},
            "builds grew from 0 to 3 between sizes 5 and 20: proportional allows at most 0 at size 20. "
            "Counts: 0 at size 5, 3 at size 20. "
            "The count at the first size is 0, so pick a first size at which this work happens.",
            id="proportional, nothing at first size",
        ),
        pytest.param(
            GrowthRule.PROPORTIONAL,
            {5: 125, 20: 501},
            "builds grew from 125 to 501 between sizes 5 and 20: proportional allows at most 500 at size 20. "
            "Counts: 125 at size 5, 501 at size 20.",
            id="proportional, just above",
        ),
        pytest.param(
            GrowthRule.PROPORTIONAL,
            {10: 1, 25: 3},
            "builds grew from 1 to 3 between sizes 10 and 25: proportional allows at most 2 at size 25. "
            "Counts: 1 at size 10, 3 at size 25.",
            id="size is no multiple of batch size",
        ),
    ],
)
def test_growth_above_rule_is_described(rule: GrowthRule, count_by_size: dict[int, int], line: str):
    failure_line = rule.describe_failed_growth("builds", count_by_size)

    assert failure_line == line
