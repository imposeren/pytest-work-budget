"""Judging the limits of a budget, as a block and as a decorator.

Docs: architecture/counting.md#work_budget
"""

import inspect
from collections.abc import AsyncGenerator, Callable, Generator
from typing import Any

import pytest
from event_counter import EventCounter
from sample_tests import run_sample_tests

from pytest_work_budget import WorkLimit, work_budget

builds = EventCounter("builds")
reads = EventCounter("reads")


class SampleTests:
    pass


def generate_items() -> Generator[None]:
    yield


async def generate_items_async() -> AsyncGenerator[None]:
    yield


# ---- Main cases ----


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("limit", "message"),
    [
        pytest.param(builds <= 11, "builds: counted 12, the budget allows at most 11.", id="at most"),
        pytest.param(builds == 11, "builds: counted 12, the budget asks for exactly 11.", id="exactly, too many"),
        pytest.param(builds == 13, "builds: counted 12, the budget asks for exactly 13.", id="exactly, too few"),
        pytest.param(
            builds <= reads,
            'builds: counted 12, the budget allows at most 4 (as counted by `EventCounter("reads")`).',
            id="other counter",
        ),
        pytest.param(
            builds == reads,
            'builds: counted 12, the budget asks for exactly 4 (as counted by `EventCounter("reads")`).',
            id="exactly other counter",
        ),
        pytest.param(
            builds <= 2 * reads + 1,
            'builds: counted 12, the budget allows at most 9 (`2 * EventCounter("reads") + 1`, with a count of 4).',
            id="factor and fixed part",
        ),
        pytest.param(
            builds <= 2 * reads,
            'builds: counted 12, the budget allows at most 8 (`2 * EventCounter("reads")`, with a count of 4).',
            id="factor alone",
        ),
        pytest.param(
            builds <= reads + 1,
            'builds: counted 12, the budget allows at most 5 (`EventCounter("reads") + 1`, with a count of 4).',
            id="fixed part alone",
        ),
        pytest.param(
            builds < reads,
            'builds: counted 12, the budget allows at most 3 (`EventCounter("reads") - 1`, with a count of 4).',
            id="less than other counter",
        ),
        pytest.param(
            builds < EventCounter("writes"),
            'builds: counted 12, the budget allows at most -1 (`EventCounter("writes") - 1`, with a count of 0).',
            id="less than other counter without work",
        ),
    ],
)
def test_unmet_limit_fails_with_its_counts(limit: WorkLimit, message: str):
    with pytest.raises(pytest.fail.Exception) as error_info, work_budget(limit):
        builds.record_events(12)
        reads.record_events(4)

    assert str(error_info.value) == message


@pytest.mark.main_case
@pytest.mark.parametrize(
    "limit",
    [
        pytest.param(builds <= 12, id="at most"),
        pytest.param(builds <= 13, id="at most, with less work"),
        pytest.param(builds == 12, id="exactly"),
        pytest.param(reads <= builds, id="other counter"),
        pytest.param(builds == 2 * reads + 4, id="factor and fixed part"),
    ],
)
def test_met_limit_passes(limit: WorkLimit):
    with work_budget(limit):
        builds.record_events(12)
        reads.record_events(4)


@pytest.mark.main_case
def test_all_unmet_limits_are_in_one_failure():
    with (
        pytest.raises(pytest.fail.Exception) as error_info,
        work_budget(builds <= 2 * reads, reads <= 4, reads == 1, builds <= 7),
    ):
        builds.record_events(12)
        reads.record_events(4)

    assert str(error_info.value) == (
        'builds: counted 12, the budget allows at most 8 (`2 * EventCounter("reads")`, with a count of 4).\n'
        "reads: counted 4, the budget asks for exactly 1.\n"
        "builds: counted 12, the budget allows at most 7."
    )


@pytest.mark.main_case
@pytest.mark.parametrize(
    "error",
    [
        pytest.param(ValueError("wrong"), id="error"),
        pytest.param(AssertionError("wrong"), id="failed assertion"),
        pytest.param(pytest.skip.Exception("no git"), id="skip"),
    ],
)
def test_exception_passes_through_unjudged(error: BaseException):
    @work_budget(builds <= 0)
    def raise_in_decorated_function() -> None:
        builds.record_events(1)
        raise error

    with pytest.raises(type(error)) as error_info_from_block, work_budget(builds <= 0):
        builds.record_events(1)
        raise error
    with pytest.raises(type(error)) as error_info_from_decorator:
        raise_in_decorated_function()

    assert error_info_from_block.value is error
    assert error_info_from_decorator.value is error


@pytest.mark.main_case
def test_budget_entered_again_counts_from_zero():
    budget = work_budget(builds == 1)

    for _ in range(2):
        with budget:
            builds.record_events(1)


@pytest.mark.main_case
def test_budget_entered_inside_itself_judges_each_block():
    budget = work_budget(builds <= 1)

    with pytest.raises(pytest.fail.Exception) as error_info, budget:
        with budget:
            builds.record_events(1)
        builds.record_events(1)

    assert str(error_info.value) == "builds: counted 2, the budget allows at most 1."


@pytest.mark.main_case
def test_recursive_decorated_function_judges_each_call():
    finished_depths: list[int] = []

    @work_budget(builds <= 2)
    def build_nested(depth: int) -> None:
        builds.record_events(1)
        if depth > 1:
            build_nested(depth - 1)
        finished_depths.append(depth)

    with pytest.raises(pytest.fail.Exception) as error_info:
        build_nested(3)

    assert str(error_info.value) == "builds: counted 3, the budget allows at most 2."
    assert finished_depths == [1, 2, 3]


@pytest.mark.main_case
def test_block_failure_points_at_its_with_line(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        from event_counter import EventCounter
        from pytest_work_budget import work_budget

        builds = EventCounter("builds")

        def test_two_blocks():
            with work_budget(builds <= 1):
                builds.record_events(1)
            with work_budget(builds <= 2):
                builds.record_events(3)
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            ">       with work_budget(builds <= 2):",
            "E       Failed: builds: counted 3, the budget allows at most 2.",
            "test_block_failure_points_at_its_with_line.py:9: Failed",
        ]
    )
    # The traceback shows no frame of the package.
    result.stdout.no_fnmatch_line("*_internal*")


@pytest.mark.main_case
def test_decorator_failure_shows_message_alone(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        from event_counter import EventCounter
        from pytest_work_budget import work_budget

        builds = EventCounter("builds")

        @work_budget(builds <= 2)
        def test_build():
            builds.record_events(3)
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "*_ test_build _*",
            "builds: counted 3, the budget allows at most 2.",
            "*= short test summary info =*",
        ],
        consecutive=True,
    )


@pytest.mark.main_case
def test_decorator_keeps_usual_forms_of_test_working(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        import pytest
        from event_counter import EventCounter
        from pytest_work_budget import work_budget

        builds = EventCounter("builds")

        @pytest.fixture
        def prepared_build():
            builds.record_events(10)
            yield "prepared"
            builds.record_events(10)

        @pytest.mark.parametrize("amount", [1, 2])
        @work_budget(builds <= 2)
        def test_marks_above(amount):
            builds.record_events(amount)

        @work_budget(builds <= 2)
        @pytest.mark.parametrize("amount", [1, 2, 3])
        def test_marks_below(amount):
            builds.record_events(amount)

        @work_budget(builds == 1)
        def test_fixture_is_not_counted(prepared_build):
            assert prepared_build == "prepared"
            builds.record_events(1)

        class TestBuild:
            @work_budget(builds == 1)
            def test_method(self, prepared_build):
                assert isinstance(self, TestBuild)
                builds.record_events(1)
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(passed=6, failed=1)
    result.stdout.fnmatch_lines(["builds: counted 3, the budget allows at most 2."])


@pytest.mark.main_case
def test_decorator_above_static_or_class_method_counts_its_body(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        import pytest
        from event_counter import EventCounter
        from pytest_work_budget import work_budget

        builds = EventCounter("builds")

        @pytest.fixture
        def prepared_build():
            return "prepared"

        class TestBuild:
            @work_budget(builds <= 2)
            @staticmethod
            def test_static_method(prepared_build):
                assert prepared_build == "prepared"
                builds.record_events(3)

            @work_budget(builds <= 2)
            @classmethod
            def test_class_method(cls, prepared_build):
                assert cls is TestBuild
                assert prepared_build == "prepared"
                builds.record_events(4)
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(failed=2)
    result.stdout.fnmatch_lines(
        [
            "*_ TestBuild.test_static_method _*",
            "builds: counted 3, the budget allows at most 2.",
            "*_ TestBuild.test_class_method _*",
            "builds: counted 4, the budget allows at most 2.",
        ],
        consecutive=True,
    )


@pytest.mark.main_case
def test_decorated_function_keeps_its_identity():
    def build(target: str, *, retries: int = 1) -> str:
        """Build a target."""
        return f"{target} {retries}"

    # Through `__dict__`, because type checkers know no such attribute of a function.
    build.__dict__["owner"] = "docs"
    decorated_build = work_budget(builds <= 1)(build)

    built_text = decorated_build("site", retries=2)

    assert built_text == "site 2"
    assert inspect.signature(decorated_build) == inspect.signature(build)
    for attribute_name in ("__name__", "__qualname__", "__module__", "__doc__", "owner"):
        assert getattr(decorated_build, attribute_name) == getattr(build, attribute_name)


@pytest.mark.main_case
def test_decorated_class_is_collection_error(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        from event_counter import EventCounter
        from pytest_work_budget import work_budget

        @work_budget(EventCounter("builds") <= 2)
        class TestBuild:
            def test_method(self):
                pass
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(
        ["E   TypeError: work_budget decorates a test function, but got the class * Decorate its test methods instead."]
    )


# ---- Side cases ----


@pytest.mark.side_case
@pytest.mark.parametrize(
    ("limits", "error_type", "message"),
    [
        pytest.param(
            [],
            ValueError,
            'work_budget takes limits such as "counter <= 8" or "counter == 1", but got none.',
            id="no limit",
        ),
        pytest.param(
            [builds == "8"],
            TypeError,
            'work_budget takes limits such as "counter <= 8" or "counter == 1", but got False.',
            id="counter compared with text",
        ),
        pytest.param(
            [builds <= 1, builds],
            TypeError,
            'work_budget takes limits such as "counter <= 8" or "counter == 1", but got EventCounter("builds").',
            id="counter without allowed count",
        ),
    ],
)
def test_wrong_argument_is_refused(limits: list[Any], error_type: type[Exception], message: str):
    with pytest.raises(error_type) as error_info:
        work_budget(*limits)

    assert str(error_info.value) == message


@pytest.mark.side_case
@pytest.mark.parametrize(
    ("target", "message"),
    [
        pytest.param(
            SampleTests,
            f"work_budget decorates a test function, but got the class {SampleTests!r}. "
            "Decorate its test methods instead.",
            id="class",
        ),
        pytest.param(
            generate_items,
            f"work_budget decorates a test function, but got the generator function {generate_items!r}. "
            "Its body would not run while the work is counted.",
            id="generator function",
        ),
        pytest.param(
            generate_items_async,
            f"work_budget decorates a test function, but got the generator function {generate_items_async!r}. "
            "Its body would not run while the work is counted.",
            id="async generator function",
        ),
        pytest.param(
            staticmethod(generate_items),
            f"work_budget decorates a test function, but got the generator function {generate_items!r}. "
            "Its body would not run while the work is counted.",
            id="generator function in static method",
        ),
    ],
)
def test_wrong_target_is_refused(target: Callable[..., object], message: str):
    with pytest.raises(TypeError) as error_info:
        work_budget(builds <= 1)(target)

    assert str(error_info.value) == message


@pytest.mark.side_case
def test_argument_named_test_reaches_the_body():
    # The decorator's own code has a parameter of this name, and Python refuses a name that is given twice.
    @work_budget(builds <= 1)
    def build(test: str) -> str:
        return test

    built_name = build(test="site")

    assert built_name == "site"


@pytest.mark.side_case
def test_decorator_below_fixture_counts_its_body(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        import pytest
        from event_counter import EventCounter
        from pytest_work_budget import work_budget

        builds = EventCounter("builds")

        @pytest.fixture
        @work_budget(builds <= 2)
        def built_site():
            builds.record_events(3)

        def test_site(built_site):
            pass
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(["builds: counted 3, the budget allows at most 2."])
