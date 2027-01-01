"""The counter of the calls of one Python function, and the watch on `sys.monitoring` that all such counters share.

Docs: architecture/counting.md#callsof
Docs: architecture/decisions/PWB-0001-sys-monitoring-for-function-calls.md
"""

import inspect
import threading
from collections.abc import Generator
from contextlib import contextmanager
from functools import cached_property
from sys import monitoring
from types import CodeType, FunctionType, MethodType
from typing import ClassVar, override

from .counters import Tally, WorkCounter


class CallsOf(WorkCounter):
    """Counts how many times the body of one Python function starts.

    - Calls that a cache answered do not count.
    - A generator or an `async def` function counts when its body first runs, not when it is called.
    - An inherited method counts for every subclass that does not override it.
    - Functions that share their code are counted together: those made by one factory function, and those under one
      decorator that does not keep `__wrapped__`.
    - Of a `functools.singledispatch` function, only the default implementation counts.
    - For a `functools.partialmethod`, give the method that it wraps. The partial method itself counts 0.
    - Calls in other processes are not counted.

    A budget or growth test with this counter raises `RuntimeError` when other tools hold both tool ids of
    `sys.monitoring` that it can use. Coverage tools normally use another id.

    Docs: guides/limit-the-work-of-a-test.md
    """

    _function: FunctionType

    def __init__(self, target: object) -> None:
        """Make a counter of the calls of the innermost function of the target.

        Args:
            target: A function or what stands for one: a method taken from its class or from an object, a
                `staticmethod`, a `classmethod`, a `property` (its getter), a `cached_property`, or a function wrapped
                by a decorator that keeps `__wrapped__`.

        Raises:
            TypeError: The target ends in no Python code, such as a class, a function written in C or a property
                without a getter.
        """
        self._function = self._find_innermost_function(target)
        self.label = f"calls of {self._function.__qualname__}"

    @override
    @contextmanager
    def counting(self, tally: Tally) -> Generator[None]:
        """Return a context manager that counts calls for as long as it is open.

        Entering it raises `RuntimeError` when other tools hold both tool ids that the counter can use.
        """
        call_watch.start(tally, self._function.__code__)
        try:
            yield
        finally:
            call_watch.stop(tally)

    @override
    def __repr__(self) -> str:
        """Return the source text that makes this counter, with the qualified name of its function."""
        return f"CallsOf({self._function.__qualname__})"

    @staticmethod
    def _find_innermost_function(target: object) -> FunctionType:
        """Return the plain function that a target of `CallsOf` stands for.

        Args:
            target: What a test gave to `CallsOf`.

        Raises:
            TypeError: The target ends in no Python code.
        """
        current_target = target
        while True:
            if isinstance(current_target, (MethodType, staticmethod, classmethod)):
                current_target = current_target.__func__
            elif isinstance(current_target, property):
                if current_target.fget is None:
                    raise TypeError(
                        f"CallsOf counts the calls of a property's getter, but {current_target!r} has none."
                    )
                current_target = current_target.fget
            elif isinstance(current_target, cached_property):
                current_target = current_target.func
            # Before the plain function, because a wrapper usually is one too. A class is left out: calling it may never
            # run the function that its `__wrapped__` names.
            elif (
                callable(current_target)
                and not isinstance(current_target, type)
                and hasattr(current_target, "__wrapped__")
            ):
                current_target = inspect.unwrap(current_target)
            elif isinstance(current_target, FunctionType):
                return current_target
            else:
                origin = "" if current_target is target else f", which stands for {current_target!r}"
                raise TypeError(
                    "CallsOf takes a function written in Python, or a method, a property or a wrapper of one, "
                    f"but got {target!r}{origin}."
                )


class CallWatch:
    """The watch on function starts that all running `CallsOf` counters share.

    It holds one tool id of `sys.monitoring` while any counter runs, and tells each counter when its function starts.

    Docs: architecture/counting.md#the-shared-tool-id
    """

    TOOL_NAME: ClassVar = "pytest-work-budget"
    # Python reserves these two for no kind of tool. The first free one is taken.
    UNRESERVED_TOOL_IDS: ClassVar = (3, 4)

    lock: threading.Lock
    tool_id: int | None
    watched_codes: dict[Tally, CodeType]

    def __init__(self) -> None:
        """Start without a tool id and without counters."""
        # Held to start or stop a counter. The callback runs inside the code under test and never takes it.
        self.lock = threading.Lock()
        self.tool_id = None
        # Code objects are compared with `is`: a module that was loaded twice has equal ones, with events of their own.
        self.watched_codes = {}

    def start(self, tally: Tally, code: CodeType) -> None:
        """Count the starts of the code in the tally from now on.

        Args:
            tally: The tally of the counter that starts.
            code: The code object of the function that the counter counts.

        Raises:
            RuntimeError: Other tools hold both tool ids.
        """
        with self.lock:
            if self.tool_id is None:
                self.tool_id = self.take_tool_id()
            monitoring.set_local_events(self.tool_id, code, monitoring.events.PY_START)
            # Only now, because a tally that stays here after a failed start would keep the tool id for ever.
            self.watched_codes[tally] = code

    def stop(self, tally: Tally) -> None:
        """Stop counting in the tally, and give back what no other counter needs.

        Args:
            tally: The tally that `start` got.

        Raises:
            RuntimeError: No tool id is held, so no counter can be running.
        """
        with self.lock:
            if self.tool_id is None:
                raise RuntimeError("A CallsOf counter was stopped while no tool id of sys.monitoring was held.")
            code = self.watched_codes.pop(tally)
            # Python 3.12 keeps the events and the callback of a freed id, and the next tool with it would get them.
            if not any(watched_code is code for watched_code in self.watched_codes.values()):
                monitoring.set_local_events(self.tool_id, code, monitoring.events.NO_EVENTS)
            if not self.watched_codes:
                monitoring.register_callback(self.tool_id, monitoring.events.PY_START, None)
                monitoring.free_tool_id(self.tool_id)
                self.tool_id = None

    def take_tool_id(self) -> int:
        """Take the first free tool id with the callback on it, and return the id.

        This also switches on again the events that other tools of the process have disabled.

        Raises:
            RuntimeError: Other tools hold both tool ids.
        """
        holder_descriptions: list[str] = []
        for tool_id in self.UNRESERVED_TOOL_IDS:
            holder_name = monitoring.get_tool(tool_id)
            if holder_name is not None:
                holder_descriptions.append(f'"{holder_name}" holds id {tool_id}')
                continue
            monitoring.use_tool_id(tool_id, self.TOOL_NAME)
            try:
                monitoring.register_callback(tool_id, monitoring.events.PY_START, self.count_started_code)
            except BaseException:
                # An audit hook can refuse the callback.
                monitoring.free_tool_id(tool_id)
                raise
            # An earlier tool with this id may have left events disabled, also when it cleaned up, and their calls would
            # not be counted. Python can only switch on the disabled events of all tools together.
            monitoring.restart_events()
            return tool_id
        raise RuntimeError(
            "CallsOf needs one of two tool ids of sys.monitoring, but other tools hold both: "
            f"{' and '.join(holder_descriptions)}. Turn one of these tools off."
        )

    def count_started_code(self, started_code: CodeType, _instruction_offset: int) -> None:
        """Tell each counter that watches this code that it has started.

        Python calls this in the thread of the code under test, and an error raised here would reach that code.

        Args:
            started_code: The code object of the function whose body starts.
            _instruction_offset: The place in the code where it starts, which Python passes and nothing here needs.
        """
        # A copy, because another thread may start or stop a counter meanwhile.
        for tally, code in self.watched_codes.copy().items():
            if code is started_code:
                tally.add()


# Module state, because the tool ids belong to the whole process: every counter that runs has to use the same one.
call_watch = CallWatch()
