"""Growth tests: running a test once per size and judging its counts.

Docs: architecture/counting.md#work_growth
"""

import inspect
import shutil
import sys
from pathlib import Path
from typing import Any

import event_counter
import pytest
from event_counter import EventCounter
from sample_tests import run_sample_tests

from pytest_work_budget import MeasuredWork, work_budget, work_growth

builds = EventCounter("builds")
reads = EventCounter("reads")
writes = EventCounter("writes")

COUNTERS_MESSAGE_START = 'work_growth takes counters such as SubprocessRuns("git") in "constant" and "proportional"'


# ---- Main cases ----


@pytest.mark.main_case
def test_body_runs_once_per_size_with_its_own_work():
    input_sizes: list[int] = []
    work_objects: list[MeasuredWork] = []

    @work_growth(input_sizes=(5, 10, 20), constant=[builds], proportional=[reads])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        input_sizes.append(input_size)
        work_objects.append(measured_work)
        # So much work outside the block that counting it at either place would break the proportional rule.
        reads.record_events(input_size * input_size * 100)
        with measured_work:
            builds.record_events(3)
            reads.record_events(input_size)
        reads.record_events(input_size * input_size * 100)

    build()

    assert input_sizes == [5, 10, 20]
    assert len(set(work_objects)) == 3


@pytest.mark.main_case
def test_all_failed_counters_are_in_one_failure_in_order():
    @work_growth(input_sizes=(5, 10, 20), constant=[EventCounter("unused calls"), builds], proportional=[reads, writes])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        with measured_work:
            writes.record_events(input_size * input_size)
            reads.record_events(input_size)
            builds.record_events(3 + input_size)

    with pytest.raises(pytest.fail.Exception) as error_info:
        build()

    assert str(error_info.value) == (
        "unused calls: counted 0 at every size, so nothing was checked. "
        'To check that work never happens, use a work_budget limit of "<= 0".\n'
        "builds grew from 8 to 13 between sizes 5 and 10: constant allows at most 8 at size 10. "
        "Counts: 8 at size 5, 13 at size 10, 23 at size 20.\n"
        "writes grew from 25 to 100 between sizes 5 and 10: proportional allows at most 50 at size 10. "
        "Counts: 25 at size 5, 100 at size 10, 400 at size 20."
    )


@pytest.mark.main_case
def test_work_never_entered_fails_at_its_size():
    input_sizes: list[int] = []

    @work_growth(input_sizes=(5, 10, 20), constant=[builds])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        input_sizes.append(input_size)
        if input_size == 5:
            with measured_work:
                builds.record_events(1)

    with pytest.raises(pytest.fail.Exception) as error_info:
        build()

    assert str(error_info.value) == 'work_growth: the test never entered "with measured_work:" at size 10.'
    assert input_sizes == [5, 10]


@pytest.mark.main_case
def test_counts_add_up_over_blocks_of_one_size():
    @work_growth(input_sizes=(5, 20), constant=[builds, reads])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        with measured_work:
            builds.record_events(1)
            reads.record_events(input_size)
        builds.record_events(100)
        with measured_work:
            builds.record_events(input_size)
            reads.record_events(1)

    with pytest.raises(pytest.fail.Exception) as error_info:
        build()

    assert str(error_info.value) == (
        "builds grew from 6 to 21 between sizes 5 and 20: constant allows at most 6 at size 20. "
        "Counts: 6 at size 5, 21 at size 20.\n"
        "reads grew from 6 to 21 between sizes 5 and 20: constant allows at most 6 at size 20. "
        "Counts: 6 at size 5, 21 at size 20."
    )


@pytest.mark.main_case
def test_budget_inside_measured_block_judges_for_itself():
    @work_growth(input_sizes=(5, 20), proportional=[builds])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        with measured_work, work_budget(builds <= 10):
            builds.record_events(input_size)

    with pytest.raises(pytest.fail.Exception) as error_info:
        build()

    assert str(error_info.value) == "builds: counted 20, the budget allows at most 10."
    assert error_info.value.__notes__ == ["work_growth: the test stopped at size 20."]


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("error_type", "message"),
    [
        pytest.param(ValueError, "wrong", id="error"),
        pytest.param(AssertionError, "wrong", id="failed assertion"),
        pytest.param(pytest.fail.Exception, "wrong", id="failure with traceback"),
        pytest.param(pytest.skip.Exception, "no git", id="skip"),
        # A context manager written as a generator could turn this one into a `RuntimeError`.
        pytest.param(StopIteration, "wrong", id="end of iterator"),
    ],
)
def test_exception_passes_through_with_size_and_nothing_is_judged(error_type: type[BaseException], message: str):
    error = error_type(message)
    input_sizes: list[int] = []

    @work_growth(input_sizes=(5, 10, 20), constant=[builds])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        input_sizes.append(input_size)
        with measured_work:
            builds.record_events(input_size)
            if input_size == 10:
                raise error

    with pytest.raises(error_type) as error_info:
        build()

    assert error_info.value is error
    assert error.__notes__ == ["work_growth: the test stopped at size 10."]
    assert input_sizes == [5, 10]


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("message", "message_with_size"),
    [
        pytest.param("wrong", "wrong\nwork_growth: the test stopped at size 5.", id="with message"),
        pytest.param("", "work_growth: the test stopped at size 5.", id="without message"),
    ],
)
def test_failure_without_traceback_has_size_in_its_message(message: str, message_with_size: str):
    error = pytest.fail.Exception(message, pytrace=False)

    @work_growth(input_sizes=(5, 20), constant=[builds])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        raise error

    with pytest.raises(pytest.fail.Exception) as error_info:
        build()

    assert error_info.value is error
    assert str(error) == message_with_size


@pytest.mark.main_case
def test_report_shows_size_for_each_way_to_stop(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        import pytest
        from event_counter import EventCounter
        from pytest_work_budget import work_budget, work_growth

        builds = EventCounter("builds")

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_error(input_size, measured_work):
            raise ValueError("wrong")

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_failure(input_size, measured_work):
            pytest.fail("no site")

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_failure_without_traceback(input_size, measured_work):
            pytest.fail("no page", pytrace=False)

        @work_growth(input_sizes=(5, 20), proportional=[builds])
        @work_budget(builds <= 8)
        def test_budget(input_size, measured_work):
            with measured_work:
                builds.record_events(input_size)

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_skip(input_size, measured_work):
            pytest.skip("no git")

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_expected_failure(input_size, measured_work):
            pytest.xfail("known")
        """
    )

    result = run_sample_tests(pytester, "-rs")

    result.assert_outcomes(failed=4, skipped=1, xfailed=1)
    result.stdout.fnmatch_lines(["E       ValueError: wrong", "E       work_growth: the test stopped at size 5."])
    result.stdout.fnmatch_lines(["E       Failed: no site", "E       work_growth: the test stopped at size 5."])
    result.stdout.fnmatch_lines(
        [
            "*_ test_failure_without_traceback _*",
            "no page",
            "work_growth: the test stopped at size 5.",
            "*_ test_budget _*",
            "builds: counted 20, the budget allows at most 8.",
            "work_growth: the test stopped at size 20.",
            "*= short test summary info =*",
        ],
        consecutive=True,
    )
    result.stdout.fnmatch_lines(["SKIPPED * no git", "*work_growth: the test stopped at size 5."], consecutive=True)


@pytest.mark.main_case
def test_failure_of_growth_test_shows_message_alone(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        from event_counter import EventCounter
        from pytest_work_budget import work_growth

        builds = EventCounter("builds")

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_growing_work(input_size, measured_work):
            with measured_work:
                builds.record_events(input_size)

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_unused_work(input_size, measured_work):
            pass
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(failed=2)
    result.stdout.fnmatch_lines(
        [
            "*_ test_growing_work _*",
            "builds grew from 5 to 20 between sizes 5 and 20: constant allows at most 5 at size 20. *",
            "*_ test_unused_work _*",
            'work_growth: the test never entered "with measured_work:" at size 5.',
            "*= short test summary info =*",
        ],
        consecutive=True,
    )


@pytest.mark.main_case
def test_supplied_arguments_work_in_any_position(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        import pytest
        from event_counter import EventCounter
        from pytest_work_budget import work_growth

        builds = EventCounter("builds")

        @pytest.fixture
        def page():
            return "index"

        def build(input_size, measured_work, page):
            assert page == "index"
            with measured_work:
                builds.record_events(input_size)

        @work_growth(input_sizes=(5, 20), proportional=[builds])
        def test_supplied_arguments_first(input_size, measured_work, page):
            build(input_size, measured_work, page)

        @work_growth(input_sizes=(5, 20), proportional=[builds])
        def test_supplied_arguments_around(measured_work, page, input_size):
            build(input_size, measured_work, page)

        @work_growth(input_sizes=(5, 20), proportional=[builds])
        def test_keyword_only_arguments(page, *, input_size, measured_work):
            build(input_size, measured_work, page)

        @work_growth(input_sizes=(5, 20), proportional=[builds])
        def test_default_values(page, input_size=1, measured_work=None):
            build(input_size, measured_work, page)

        class TestBuild:
            @work_growth(input_sizes=(5, 20), proportional=[builds])
            def test_method(self, input_size, page, measured_work):
                assert isinstance(self, TestBuild)
                build(input_size, measured_work, page)
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(passed=5)


@pytest.mark.main_case
def test_each_parameter_set_runs_all_sizes(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        import pytest
        from event_counter import EventCounter
        from pytest_work_budget import work_growth

        builds = EventCounter("builds")

        @pytest.mark.parametrize("fixed_part", [1, 2])
        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_build(fixed_part, input_size, measured_work):
            with measured_work:
                builds.record_events(fixed_part + input_size)
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(failed=2)
    result.stdout.fnmatch_lines(["builds grew from 6 to 21 between *", "builds grew from 7 to 22 between *"])


@pytest.mark.main_case
def test_growth_tests_run_under_xdist(pytester: pytest.Pytester):
    # The processes of `pytest-xdist` do not get the import path of this one.
    shutil.copy(event_counter.__file__, pytester.path)
    pytester.makepyfile(
        """
        import pytest
        from event_counter import EventCounter
        from pytest_work_budget import work_growth

        builds = EventCounter("builds")

        @pytest.mark.parametrize("fixed_part", [1, 2, 3])
        @work_growth(input_sizes=(5, 20), proportional=[builds])
        def test_kept_rule(fixed_part, input_size, measured_work):
            with measured_work:
                builds.record_events(fixed_part + input_size)

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_broken_rule(input_size, measured_work):
            with measured_work:
                builds.record_events(input_size)

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_failure_without_traceback(input_size, measured_work):
            pytest.fail("no page", pytrace=False)
        """
    )

    result = run_sample_tests(pytester, "-n", "2")

    result.assert_outcomes(passed=3, failed=2)
    result.stdout.fnmatch_lines(["2 workers *"])
    result.stdout.fnmatch_lines(["builds grew from 5 to 20 between sizes 5 and 20: *"])
    result.stdout.fnmatch_lines(["no page", "work_growth: the test stopped at size 5."], consecutive=True)


@pytest.mark.main_case
def test_signature_leaves_out_supplied_arguments():
    def build(tmp_path: Path, input_size: int, *, measured_work: MeasuredWork, target: str = "site") -> None:
        pass

    def build_without_supplied_arguments(tmp_path: Path, *, target: str = "site") -> None:
        pass

    decorated_build = work_growth(input_sizes=(5, 20), constant=[builds])(build)

    assert inspect.signature(decorated_build) == inspect.signature(build_without_supplied_arguments)


@pytest.mark.main_case
@pytest.mark.skipif(sys.version_info < (3, 14), reason="Python evaluates annotations at once before 3.14")
def test_type_checking_only_import_in_annotation_is_accepted(pytester: pytest.Pytester):
    pytester.makepyfile(
        """
        from typing import TYPE_CHECKING
        from event_counter import EventCounter
        from pytest_work_budget import work_growth

        if TYPE_CHECKING:
            from pathlib import Path
            from pytest_work_budget import MeasuredWork

        builds = EventCounter("builds")

        @work_growth(input_sizes=(5, 20), constant=[builds])
        def test_build(tmp_path: Path, input_size: int, measured_work: MeasuredWork):
            with measured_work:
                builds.record_events(1)
        """
    )

    result = run_sample_tests(pytester)

    result.assert_outcomes(passed=1)


# ---- Side cases ----


@pytest.mark.side_case
def test_open_work_is_not_opened_again():
    @work_growth(input_sizes=(5, 20), constant=[builds])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        with measured_work, measured_work:
            pass

    with pytest.raises(RuntimeError) as error_info:
        build()

    assert str(error_info.value) == (
        'The "measured_work" object of work_growth is already open, and opening it again would count its work twice. '
        'Close its "with measured_work:" block first.'
    )


@pytest.mark.side_case
@pytest.mark.parametrize(
    ("arguments", "error_type", "message"),
    [
        pytest.param(
            {"input_sizes": (5,), "constant": [builds]},
            ValueError,
            "The input sizes of work_growth must be two or more numbers in rising order, but got (5,).",
            id="one size",
        ),
        pytest.param(
            {"input_sizes": (5, 20, 20), "constant": [builds]},
            ValueError,
            "The input sizes of work_growth must be two or more numbers in rising order, but got (5, 20, 20).",
            id="same size twice",
        ),
        pytest.param(
            {"input_sizes": (0, 20), "constant": [builds]},
            ValueError,
            "Each input size of work_growth must be a whole number (an int) of 1 or more, but got 0.",
            id="size 0",
        ),
        pytest.param(
            {"input_sizes": (5, 20.0), "constant": [builds]},
            ValueError,
            "Each input size of work_growth must be a whole number (an int) of 1 or more, but got 20.0.",
            id="size is no whole number",
        ),
        pytest.param({"input_sizes": (5, 20)}, ValueError, f"{COUNTERS_MESSAGE_START}, but got none.", id="no counter"),
        pytest.param(
            {"input_sizes": (5, 20), "constant": [builds, reads], "proportional": [writes, builds]},
            ValueError,
            f'{COUNTERS_MESSAGE_START}, each counter object only once, but got EventCounter("builds") twice.',
            id="counter in both lists",
        ),
        pytest.param(
            {"input_sizes": (5, 20), "constant": [builds], "proportional": ["git"]},
            TypeError,
            f"{COUNTERS_MESSAGE_START}, but got 'git'.",
            id="no counter object",
        ),
    ],
)
def test_wrong_argument_is_refused(arguments: dict[str, Any], error_type: type[Exception], message: str):
    with pytest.raises(error_type) as error_info:
        work_growth(**arguments)

    assert str(error_info.value) == message


@pytest.mark.side_case
def test_two_counters_with_same_label_are_accepted():
    # With `==` or `in` in place of `is`, every two counters would look the same.
    work_growth(input_sizes=(1, 2), constant=[EventCounter("builds"), EventCounter("builds")])


@pytest.mark.side_case
def test_later_change_of_argument_lists_has_no_effect():
    input_sizes = [5, 20]
    counters = [builds]
    seen_sizes: list[int] = []

    @work_growth(input_sizes=input_sizes, constant=counters)
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        seen_sizes.append(input_size)
        with measured_work:
            builds.record_events(1)

    input_sizes.append(1)
    counters.append(reads)
    build()

    assert seen_sizes == [5, 20]


@pytest.mark.side_case
def test_returned_value_reaches_pytest():
    # Without it, `pytest` could not warn about a test that returns a check in place of asserting it.
    @work_growth(input_sizes=(5, 20), constant=[builds])
    def build(input_size: int, measured_work: MeasuredWork) -> bool:
        with measured_work:
            builds.record_events(1)
        return input_size == 20

    returned_value = build()

    assert returned_value is True


@pytest.mark.side_case
def test_decorator_applied_twice_is_refused_by_python():
    # Without this error, the inner decorator would silently replace what the outer one supplies.
    @work_growth(input_sizes=(5, 20), constant=[builds])
    @work_growth(input_sizes=(5, 20), constant=[builds])
    def build(input_size: int, measured_work: MeasuredWork) -> None:
        pass

    with pytest.raises(TypeError, match="got multiple values for keyword argument"):
        build()
