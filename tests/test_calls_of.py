"""Counting the calls of one Python function.

Docs: architecture/counting.md#callsof
"""

import asyncio
import functools
import sys
from collections.abc import AsyncGenerator, Callable, Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from types import CodeType, FunctionType, ModuleType
from typing import override

import pytest

from pytest_work_budget import CallsOf, work_budget
from pytest_work_budget._internal.counting_block import CountingBlock

PYTEST_TIMEOUT_S = 60

# The parts of `sys.monitoring` that the counter and the other tools of these tests share. The counter takes the first
# of the two ids when it is free, and otherwise the second.
FIRST_TOOL_ID = 3
SECOND_TOOL_ID = 4
NO_EVENTS = sys.monitoring.events.NO_EVENTS
PY_START = sys.monitoring.events.PY_START


def pass_through[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """Decorate with a wrapper that keeps `__wrapped__`."""

    @functools.wraps(function)
    def call_function(*args: P.args, **kwargs: P.kwargs) -> R:
        return function(*args, **kwargs)

    return call_function


def pass_through_unnamed(function: Callable[[], None]) -> Callable[[], None]:
    """Decorate with a wrapper that does not keep `__wrapped__`."""

    def call_function() -> None:
        function()

    return call_function


def make_builder(output_name: str) -> Callable[[], str]:
    def build() -> str:
        return output_name

    return build


def read_doc() -> None:
    pass


def parse_doc() -> None:
    pass


@functools.lru_cache(maxsize=8)
def render_page(name: str) -> str:
    return name


class Git:
    def read_tree(self) -> None:
        pass

    @staticmethod
    def find_program() -> None:
        pass

    @classmethod
    def open_repo(cls) -> None:
        pass

    @property
    def branch(self) -> str:
        return "main"

    @functools.cached_property
    def version(self) -> str:
        return "2"

    @pass_through
    @pass_through
    def fetch(self) -> None:
        pass

    @property
    @pass_through
    def remote(self) -> str:
        return "origin"

    @staticmethod
    @pass_through
    def list_aliases() -> None:
        pass


class BareGit(Git):
    pass


class FakeGit(Git):
    @override
    def read_tree(self) -> None:
        pass


class ClassWithWrapped:
    # Following `__wrapped__` here would count a function that calling the class may never run.
    __wrapped__ = read_doc


@contextmanager
def hold_tool_id(tool_id: int, name: str) -> Generator[None]:
    """Be another tool that uses a tool id."""
    sys.monitoring.use_tool_id(tool_id, name)
    try:
        yield
    finally:
        sys.monitoring.free_tool_id(tool_id)


def copy_with_own_code(function: FunctionType) -> FunctionType:
    """Return the function that a second load of its module would give, with a code object of its own."""
    return FunctionType(function.__code__.replace(), function.__globals__, function.__name__)


# ---- Main cases ----


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("target", "call_target", "name"),
    [
        pytest.param(read_doc, read_doc, "read_doc", id="function"),
        pytest.param(Git.read_tree, lambda: Git().read_tree(), "Git.read_tree", id="method from class"),
        pytest.param(Git().read_tree, lambda: Git().read_tree(), "Git.read_tree", id="method from object"),
        pytest.param(Git.find_program, Git.find_program, "Git.find_program", id="static method from class"),
        pytest.param(vars(Git)["find_program"], Git.find_program, "Git.find_program", id="staticmethod"),
        pytest.param(Git.open_repo, Git.open_repo, "Git.open_repo", id="class method from class"),
        pytest.param(vars(Git)["open_repo"], Git.open_repo, "Git.open_repo", id="classmethod"),
        pytest.param(Git.branch, lambda: Git().branch, "Git.branch", id="property"),
        pytest.param(Git.version, lambda: Git().version, "Git.version", id="cached_property"),
        pytest.param(Git.fetch, lambda: Git().fetch(), "Git.fetch", id="method behind two decorators"),
        pytest.param(Git().fetch, lambda: Git().fetch(), "Git.fetch", id="bound method behind two decorators"),
        pytest.param(Git.remote, lambda: Git().remote, "Git.remote", id="property behind decorator"),
        pytest.param(
            vars(Git)["list_aliases"], Git.list_aliases, "Git.list_aliases", id="staticmethod behind decorator"
        ),
    ],
)
def test_each_call_of_target_counts_once(target: object, call_target: Callable[[], object], name: str):
    counter = CallsOf(target)

    with CountingBlock([counter]) as block:
        call_target()
        parse_doc()
        call_target()
    call_target()

    assert block.counts == (2,)
    assert counter.label == f"calls of {name}"
    assert repr(counter) == f"CallsOf({name})"


@pytest.mark.main_case
def test_budget_failure_names_functions():
    with pytest.raises(pytest.fail.Exception) as error_info, work_budget(CallsOf(Git.read_tree) <= CallsOf(read_doc)):
        Git().read_tree()

    assert str(error_info.value) == (
        "calls of Git.read_tree: counted 1, the budget allows at most 0 (as counted by `CallsOf(read_doc)`)."
    )


@pytest.mark.main_case
def test_call_that_cache_answers_is_not_counted():
    git = Git()
    render_page.cache_clear()

    with CountingBlock([CallsOf(render_page), CallsOf(Git.version)]) as block:
        for page_name in ("index", "index", "guide"):
            render_page(page_name)
        assert git.version == git.version

    assert block.counts == (2, 1)


@pytest.mark.main_case
def test_generator_counts_when_its_body_first_runs():
    def list_pages() -> Generator[int]:
        yield 1
        yield 2

    with CountingBlock([CallsOf(list_pages)]) as block:
        list_pages()
        pages = list_pages()
        counts_before_first_page = block.counts
        assert list(pages) == [1, 2]

    assert counts_before_first_page == (0,)
    assert block.counts == (1,)


@pytest.mark.main_case
def test_async_function_counts_when_its_body_first_runs():
    async def load_page() -> None:
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    async def list_pages() -> AsyncGenerator[int]:
        yield 1
        await asyncio.sleep(0)
        yield 2

    async def load_pages() -> None:
        await asyncio.gather(load_page(), load_page())
        assert [page async for page in list_pages()] == [1, 2]

    with CountingBlock([CallsOf(load_page), CallsOf(list_pages)]) as block:
        list_pages()
        unawaited_coroutine = load_page()
        # Without this, Python warns about it.
        unawaited_coroutine.close()
        counts_before_first_run = block.counts
        asyncio.run(load_pages())

    assert counts_before_first_run == (0, 0)
    assert block.counts == (2, 1)


@pytest.mark.main_case
def test_inherited_method_counts_and_override_does_not():
    with CountingBlock([CallsOf(Git.read_tree), CallsOf(BareGit.read_tree), CallsOf(FakeGit.read_tree)]) as block:
        Git().read_tree()
        BareGit().read_tree()
        FakeGit().read_tree()

    assert block.counts == (2, 2, 1)


@pytest.mark.main_case
def test_function_imported_by_name_elsewhere_counts():
    # What `from docs import read_doc as read` in another module does, before the counter exists.
    site_module = ModuleType("site_module")
    vars(site_module)["read"] = read_doc

    with CountingBlock([CallsOf(read_doc)]) as block:
        site_module.read()

    assert block.counts == (1,)


@pytest.mark.main_case
def test_functions_that_share_code_count_together():
    build_site, build_guide = make_builder("site"), make_builder("guide")
    decorated_read, decorated_parse = pass_through_unnamed(read_doc), pass_through_unnamed(parse_doc)

    with CountingBlock([CallsOf(build_site), CallsOf(decorated_read)]) as block:
        build_site()
        build_guide()
        decorated_read()
        decorated_parse()

    assert block.counts == (2, 2)


@pytest.mark.main_case
def test_functions_with_equal_code_count_apart():
    # A module that is loaded twice gives two code objects, which `==` takes for the same.
    first_read, second_read = copy_with_own_code(read_doc), copy_with_own_code(read_doc)
    assert first_read.__code__ == second_read.__code__
    assert first_read.__code__ is not second_read.__code__

    with CountingBlock([CallsOf(first_read), CallsOf(second_read)]) as block:
        first_read()
        second_read()
        second_read()

    assert block.counts == (1, 2)


@pytest.mark.main_case
def test_calls_from_other_threads_count():
    # The executor stands last, so that all its threads end before the block closes.
    with CountingBlock([CallsOf(read_doc)]) as block, ThreadPoolExecutor(max_workers=4) as executor:
        for _ in range(3):
            executor.submit(read_doc)

    assert block.counts == (3,)


@pytest.mark.main_case
def test_inner_block_that_closes_leaves_outer_one_counting():
    counter = CallsOf(read_doc)

    with CountingBlock([counter]) as outer_block:
        with CountingBlock([counter]) as inner_block:
            read_doc()
        read_doc()

    assert outer_block.counts == (2,)
    assert inner_block.counts == (1,)


@pytest.mark.main_case
def test_blocks_opened_in_parallel_threads_count_correctly():
    # One function per thread, so that no thread counts the calls of another.
    functions = [copy_with_own_code(read_doc) for _ in range(4)]

    def count_in_many_blocks(function: FunctionType) -> set[tuple[int, ...]]:
        # Each tuple holds one count per counter of the block.
        distinct_counts: set[tuple[int, ...]] = set()
        for _ in range(200):
            with CountingBlock([CallsOf(function)]) as block:
                function()
            distinct_counts.add(block.counts)
        return distinct_counts

    # Threads that take turns this often meet while they take and free the shared tool id. With Python's own interval,
    # the test would almost never notice a missing lock there.
    previous_interval_s = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        with ThreadPoolExecutor(max_workers=len(functions)) as executor:
            counts_by_thread = list(executor.map(count_in_many_blocks, functions))
    finally:
        sys.setswitchinterval(previous_interval_s)

    assert counts_by_thread == [{(1,)}] * len(functions)
    # The last block to close gave the tool id back.
    assert sys.monitoring.get_tool(FIRST_TOOL_ID) is None


@pytest.mark.main_case
def test_next_tool_with_same_id_gets_no_leftover_events():
    codes_from_events: list[CodeType] = []

    def record_code(code: CodeType, _instruction_offset: int) -> None:
        codes_from_events.append(code)

    with CountingBlock([CallsOf(read_doc), CallsOf(parse_doc)]):
        assert sys.monitoring.get_tool(FIRST_TOOL_ID) == "pytest-work-budget"
    assert sys.monitoring.get_tool(FIRST_TOOL_ID) is None

    # Another tool takes the id that the block gave back. Events that the block left switched on would reach it.
    with hold_tool_id(FIRST_TOOL_ID, "next tool"):
        previous_callback = sys.monitoring.register_callback(FIRST_TOOL_ID, PY_START, record_code)
        read_doc()
        parse_doc()
        sys.monitoring.register_callback(FIRST_TOOL_ID, PY_START, None)

    assert previous_callback is None
    assert codes_from_events == []


@pytest.mark.main_case
@pytest.mark.parametrize(
    "should_clean_up",
    [pytest.param(True, id="tool that cleaned up"), pytest.param(False, id="tool that only freed its id")],
)
def test_function_disabled_by_earlier_tool_counts(should_clean_up: bool):
    # A new code object, which has not run yet.
    function = copy_with_own_code(read_doc)
    codes_from_events: list[CodeType] = []

    def disable_event(code: CodeType, _instruction_offset: int) -> object:
        codes_from_events.append(code)
        return sys.monitoring.DISABLE

    with hold_tool_id(FIRST_TOOL_ID, "earlier tool"):
        sys.monitoring.register_callback(FIRST_TOOL_ID, PY_START, disable_event)
        # For all code, as coverage tools do. Python then keeps the event of a function disabled until its next run,
        # also after the tool cleaned up.
        sys.monitoring.set_events(FIRST_TOOL_ID, PY_START)
        function()
        function()
        if should_clean_up:
            sys.monitoring.set_events(FIRST_TOOL_ID, NO_EVENTS)
            sys.monitoring.register_callback(FIRST_TOOL_ID, PY_START, None)
    assert codes_from_events.count(function.__code__) == 1

    # The function does not run between the tool and the block, because that could switch its event on again.
    with CountingBlock([CallsOf(function)]) as block:
        function()
        function()
    # Python 3.12 keeps the events of a freed id, and the next test that uses the id would get them.
    with hold_tool_id(FIRST_TOOL_ID, "cleanup"):
        sys.monitoring.set_events(FIRST_TOOL_ID, NO_EVENTS)

    assert block.counts == (2,)


@pytest.mark.main_case
def test_event_of_function_ends_with_its_last_watcher():
    with CountingBlock([CallsOf(read_doc)]):
        with CountingBlock([CallsOf(parse_doc)]):
            events_in_inner_block = sys.monitoring.get_local_events(FIRST_TOOL_ID, parse_doc.__code__)
        events_after_inner_block = sys.monitoring.get_local_events(FIRST_TOOL_ID, parse_doc.__code__)

    assert events_in_inner_block == PY_START
    assert events_after_inner_block == 0


@pytest.mark.main_case
def test_id_4_is_used_when_id_3_is_taken():
    with hold_tool_id(FIRST_TOOL_ID, "other tool"):
        with CountingBlock([CallsOf(read_doc)]) as block:
            read_doc()
            names_in_block = (sys.monitoring.get_tool(FIRST_TOOL_ID), sys.monitoring.get_tool(SECOND_TOOL_ID))
        names_after_block = (sys.monitoring.get_tool(FIRST_TOOL_ID), sys.monitoring.get_tool(SECOND_TOOL_ID))

    assert block.counts == (1,)
    assert names_in_block == ("other tool", "pytest-work-budget")
    assert names_after_block == ("other tool", None)


@pytest.mark.main_case
def test_counting_works_under_pytest_cov(pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch):
    # The way of measuring that uses `sys.monitoring` too. It is not the default on Python 3.12.
    monkeypatch.setenv("COVERAGE_CORE", "sysmon")
    pytester.makepyfile(
        docs_reader="""
        def read_doc():
            return "text"
        """,
        test_docs_reader="""
        import sys

        from docs_reader import read_doc
        from pytest_work_budget import CallsOf, work_budget

        def test_reads():
            with work_budget(CallsOf(read_doc) == 2):
                read_doc()
                read_doc()
            assert sys.monitoring.get_tool(sys.monitoring.COVERAGE_ID) is not None
        """,
    )

    result = pytester.runpytest_subprocess("--cov=docs_reader", "--cov-report=term", timeout=PYTEST_TIMEOUT_S)

    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["docs_reader.py * 100%"])


# ---- Side cases ----


@pytest.mark.side_case
def test_both_ids_taken_is_error_that_names_their_tools():
    with (
        hold_tool_id(FIRST_TOOL_ID, "first tool"),
        hold_tool_id(SECOND_TOOL_ID, "second tool"),
        pytest.raises(RuntimeError) as error_info,
        CountingBlock([CallsOf(read_doc)]),
    ):
        pass

    assert str(error_info.value) == (
        "CallsOf needs one of two tool ids of sys.monitoring, but other tools hold both: "
        f'"first tool" holds id {FIRST_TOOL_ID} and "second tool" holds id {SECOND_TOOL_ID}. '
        "Turn one of these tools off."
    )
    # The failed start must not keep a later block from counting.
    with CountingBlock([CallsOf(read_doc)]) as later_block:
        read_doc()
    assert later_block.counts == (1,)


@pytest.mark.side_case
def test_refused_callback_leaves_id_free(monkeypatch: pytest.MonkeyPatch):
    def refuse_callback(*_args: object) -> None:
        raise PermissionError("refused by an audit hook")

    # A real audit hook would stay for the life of the process.
    monkeypatch.setattr(sys.monitoring, "register_callback", refuse_callback)

    with pytest.raises(PermissionError), CountingBlock([CallsOf(read_doc)]):
        pass

    assert sys.monitoring.get_tool(FIRST_TOOL_ID) is None


@pytest.mark.side_case
@pytest.mark.parametrize(
    ("target", "message_end"),
    [
        pytest.param(len, "but got <built-in function len>.", id="function written in C"),
        pytest.param(Git, f"but got {Git!r}.", id="class"),
        pytest.param(ClassWithWrapped, f"but got {ClassWithWrapped!r}.", id="class with wrapped attribute"),
        pytest.param("read_doc", "but got 'read_doc'.", id="text"),
        pytest.param(
            staticmethod(len),
            "but got <staticmethod(<built-in function len>)>, which stands for <built-in function len>.",
            id="staticmethod of function written in C",
        ),
    ],
)
def test_target_without_python_code_is_refused(target: object, message_end: str):
    with pytest.raises(TypeError) as error_info:
        CallsOf(target)

    assert str(error_info.value) == (
        f"CallsOf takes a function written in Python, or a method, a property or a wrapper of one, {message_end}"
    )


@pytest.mark.side_case
def test_property_without_getter_is_refused():
    setter_only_property = property(None, lambda _owner, _value: None)

    with pytest.raises(TypeError) as error_info:
        CallsOf(setter_only_property)

    assert (
        str(error_info.value)
        == f"CallsOf counts the calls of a property's getter, but {setter_only_property!r} has none."
    )
