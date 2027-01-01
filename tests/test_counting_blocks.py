"""Starting and stopping counters in a counting block.

Docs: architecture/counting.md#the-counting-block
"""

from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass

import pytest
from event_counter import EventCounter

from pytest_work_budget import Tally, WorkCounter
from pytest_work_budget._internal.counting_block import CountingBlock


@dataclass(eq=False)
class LoggingCounter(WorkCounter):
    """Writes down when it starts and stops, and counts `amount` only after the block has ended."""

    label: str
    log: list[str]
    amount: int = 0

    @contextmanager
    def counting(self, tally: Tally) -> Generator[None]:
        self.log.append(f"start {self.label}")
        yield
        self.log.append(f"stop {self.label}")
        tally.add(self.amount)


class CounterFailingAtStart(WorkCounter):
    label = "failing at start"

    @contextmanager
    def counting(self, tally: Tally) -> Generator[None]:
        raise RuntimeError("cannot start")
        # Never reached, but it makes this a generator, so that the error comes when the counter is entered.
        yield


class CounterFailingAtStop(WorkCounter):
    label = "failing at stop"

    @contextmanager
    def counting(self, tally: Tally) -> Generator[None]:
        yield
        raise RuntimeError("cannot stop")


# ---- Main cases ----


@pytest.mark.main_case
def test_counters_start_in_order_and_stop_in_reverse():
    log: list[str] = []

    with CountingBlock([LoggingCounter("a", log, amount=3), LoggingCounter("b", log, amount=5)]) as block:
        log.append("body")

    assert log == ["start a", "start b", "body", "stop b", "stop a"]
    assert block.counts == (3, 5)


@pytest.mark.main_case
def test_one_counter_twice_has_two_counts():
    log: list[str] = []
    counter = LoggingCounter("a", log, amount=3)

    with CountingBlock([counter, counter]) as block:
        pass

    assert log == ["start a", "start a", "stop a", "stop a"]
    assert block.counts == (3, 3)


@pytest.mark.main_case
def test_nested_blocks_count_for_themselves():
    counter = EventCounter("events")

    with CountingBlock([counter]) as outer_block:
        counter.record_events()
        with CountingBlock([counter]) as inner_block:
            counter.record_events()
        counter.record_events()

    assert outer_block.counts == (3,)
    assert inner_block.counts == (1,)


@pytest.mark.main_case
def test_overlapping_blocks_count_for_themselves():
    counter = EventCounter("events")
    first_block = CountingBlock([counter])
    second_block = CountingBlock([counter])

    first_block.__enter__()
    counter.record_events()
    second_block.__enter__()
    counter.record_events()
    first_block.__exit__(None, None, None)
    # Work after a block closed counts only in the block that is still open.
    counter.record_events()
    counter.record_events()
    second_block.__exit__(None, None, None)

    assert first_block.counts == (2,)
    assert second_block.counts == (3,)


@pytest.mark.main_case
def test_counter_stops_normally_when_block_raises():
    log: list[str] = []
    block = CountingBlock([LoggingCounter("a", log, amount=3)])

    with pytest.raises(AssertionError, match="^the test's own error$"), block:
        raise AssertionError("the test's own error")

    assert log == ["start a", "stop a"]
    assert block.counts == (3,)


@pytest.mark.main_case
def test_work_from_other_threads_counts():
    counter = EventCounter("events")

    # The executor stands last, so that all its threads end before the block closes.
    with CountingBlock([counter]) as block, ThreadPoolExecutor(max_workers=4) as executor:
        for _ in range(3):
            executor.submit(counter.record_events)

    assert block.counts == (3,)


# ---- Side cases ----


@pytest.mark.side_case
def test_counter_that_cannot_start_stops_earlier_ones():
    log: list[str] = []
    counters = [LoggingCounter("a", log), CounterFailingAtStart(), LoggingCounter("b", log)]

    with pytest.raises(RuntimeError, match="^cannot start$"), CountingBlock(counters):
        log.append("body")

    assert log == ["start a", "stop a"]


@pytest.mark.side_case
def test_counter_that_raises_at_stop_leaves_no_other_running():
    log: list[str] = []
    counters = [LoggingCounter("a", log), CounterFailingAtStop(), LoggingCounter("b", log)]

    with pytest.raises(RuntimeError, match="^cannot stop$"), CountingBlock(counters):
        pass

    assert log == ["start a", "start b", "stop b", "stop a"]


@pytest.mark.side_case
def test_counter_error_keeps_test_error_as_context():
    log: list[str] = []
    test_error = AssertionError("the test's own error")

    with (
        pytest.raises(RuntimeError, match="^cannot stop$") as error_info,
        CountingBlock([LoggingCounter("a", log), CounterFailingAtStop()]),
    ):
        raise test_error

    assert error_info.value.__context__ is test_error
    assert log == ["start a", "stop a"]
