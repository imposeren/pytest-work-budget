"""The decorators on async tests, under the two pytest plugins that run them.

Docs: architecture/counting.md#the-test-wrapper
"""

import asyncio
import functools
import re
from collections.abc import Awaitable, Callable, Generator

import pytest
from event_counter import EventCounter

from pytest_work_budget import MeasuredWork, work_budget, work_growth

builds = EventCounter("builds")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def hide_async_def[**P, R](function: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
    """Decorate with a wrapper that returns what to await, but is no `async def` function itself."""

    @functools.wraps(function)
    def call_function(*args: P.args, **kwargs: P.kwargs) -> Awaitable[R]:
        return function(*args, **kwargs)

    return call_function


class FinishedBuild:
    """Can be awaited, but is no coroutine and has no `close`."""

    def __await__(self) -> Generator[None]:
        yield


# ---- Main cases ----


# With `==`, these two fail when the block closes before the body has run.
@pytest.mark.main_case
@pytest.mark.asyncio
@work_budget(builds == 2)
async def test_awaited_body_is_counted_under_pytest_asyncio():
    builds.record_events(1)
    await asyncio.sleep(0)
    builds.record_events(1)


@pytest.mark.main_case
@pytest.mark.anyio
@work_budget(builds == 2)
async def test_awaited_body_is_counted_under_anyio():
    builds.record_events(1)
    await asyncio.sleep(0)
    builds.record_events(1)


@pytest.mark.main_case
def test_unmet_limit_fails_after_awaited_body():
    @work_budget(builds <= 1)
    async def build() -> None:
        await asyncio.sleep(0)
        builds.record_events(2)

    with pytest.raises(pytest.fail.Exception) as error_info:
        asyncio.run(build())

    assert str(error_info.value) == "builds: counted 2, the budget allows at most 1."


@pytest.mark.main_case
def test_failed_assertion_in_awaited_body_passes_through_unjudged():
    error = AssertionError("wrong")

    @work_budget(builds <= 0)
    async def build() -> None:
        await asyncio.sleep(0)
        builds.record_events(1)
        raise error

    with pytest.raises(AssertionError) as error_info:
        asyncio.run(build())

    assert error_info.value is error


# These two fail with "never entered" when the body is not awaited.
@pytest.mark.main_case
@pytest.mark.asyncio
@work_growth(input_sizes=(5, 20), proportional=[builds])
async def test_growth_test_is_awaited_under_pytest_asyncio(input_size: int, measured_work: MeasuredWork):
    with measured_work:
        await asyncio.sleep(0)
        builds.record_events(input_size)


@pytest.mark.main_case
@pytest.mark.anyio
@work_growth(input_sizes=(5, 20), proportional=[builds])
async def test_growth_test_is_awaited_under_anyio(input_size: int, measured_work: MeasuredWork):
    with measured_work:
        await asyncio.sleep(0)
        builds.record_events(input_size)


@pytest.mark.main_case
@pytest.mark.asyncio
@work_budget(builds == 25)
@work_growth(input_sizes=(5, 20), proportional=[builds])
async def test_budget_above_growth_test_counts_all_sizes_together(input_size: int, measured_work: MeasuredWork):
    with measured_work:
        await asyncio.sleep(0)
        builds.record_events(input_size)


@pytest.mark.main_case
def test_growth_above_rule_fails_after_last_awaited_body():
    @work_growth(input_sizes=(5, 20), constant=[builds])
    async def build(input_size: int, measured_work: MeasuredWork) -> None:
        with measured_work:
            await asyncio.sleep(0)
            builds.record_events(input_size)

    with pytest.raises(pytest.fail.Exception) as error_info:
        asyncio.run(build())

    assert str(error_info.value) == (
        "builds grew from 5 to 20 between sizes 5 and 20: constant allows at most 5 at size 20. "
        "Counts: 5 at size 5, 20 at size 20."
    )


@pytest.mark.main_case
def test_error_in_awaited_growth_test_passes_through_with_size():
    error = ValueError("wrong")

    @work_growth(input_sizes=(5, 20), constant=[builds])
    async def build(input_size: int, measured_work: MeasuredWork) -> None:
        with measured_work:
            await asyncio.sleep(0)
            raise error

    with pytest.raises(ValueError, match="wrong") as error_info:
        asyncio.run(build())

    assert error_info.value is error
    assert error.__notes__ == ["work_growth: the test stopped at size 5."]


# Judged when it returns, such a test would pass with nothing counted. Without closing the coroutine, Python would warn
# that it was never awaited, which is an error in this run.
@pytest.mark.main_case
def test_budget_refuses_test_whose_async_def_is_hidden():
    @work_budget(builds <= 0)
    @hide_async_def
    async def build() -> None:
        builds.record_events(1)

    with pytest.raises(TypeError) as error_info:
        build()

    assert re.fullmatch(
        r"work_budget judges a test when it returns, but <function .*build at \w+> returned "
        r"<coroutine object .*build at \w+>, whose work runs only when it is awaited\. "
        r"Another decorator hides the `async def`: move work_budget under it, directly above the `async def`\.",
        str(error_info.value),
    )


# ---- Side cases ----


@pytest.mark.side_case
def test_returned_awaitable_that_is_no_coroutine_is_refused():
    # Only a coroutine can be closed, and trying it here would hide the error behind another one.
    @work_budget(builds <= 0)
    def build() -> FinishedBuild:
        return FinishedBuild()

    with pytest.raises(TypeError, match="^work_budget judges a test when it returns, "):
        build()
