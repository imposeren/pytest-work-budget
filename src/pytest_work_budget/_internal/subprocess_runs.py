"""The counter of started subprocesses, and the audit hook that all such counters share.

Docs: architecture/counting.md#subprocessruns
Docs: architecture/decisions/PWB-0002-audit-hook-for-subprocesses.md
"""

import os
import sys
import threading
from collections.abc import Generator
from contextlib import contextmanager
from typing import override

from .counters import Tally, WorkCounter


class SubprocessRuns(WorkCounter):
    """Counts the processes that are started through the `subprocess` module, also by `asyncio`.

    - An attempt that fails counts too, for example when the program is not installed.
    - A command run through a shell counts as the shell, not as the programs in the command line.
    - Not counted: processes started without that module, such as by `os.system`, `os.fork`, `multiprocessing` or the
      event loop of `uvloop`, and processes that a child process starts.

    Docs: guides/limit-the-work-of-a-test.md
    """

    _program_name: str | None

    def __init__(self, program_name: str | None = None) -> None:
        """Make a counter of all processes, or of those of one program.

        Args:
            program_name: The file name of the program, such as `git`, without a path or arguments. It is compared
                exactly with the last path part of the started executable. `None` counts every program.

        Raises:
            ValueError: The name is empty, holds a `/` or is no string, so it could never match.
        """
        if program_name is not None and (not isinstance(program_name, str) or not program_name or "/" in program_name):
            raise ValueError(
                'The program of SubprocessRuns must be a file name such as "git", without a path, '
                f"but got {program_name!r}."
            )
        self._program_name = program_name
        self.label = "subprocess runs" if program_name is None else f"{program_name} subprocess runs"

    @override
    @contextmanager
    def counting(self, tally: Tally) -> Generator[None]:
        """Return a context manager that counts started processes for as long as it is open.

        Entering the first one adds an audit hook to Python, which stays for the life of the process.
        """
        process_watch.start(tally, self._program_name)
        try:
            yield
        finally:
            process_watch.stop(tally)

    @override
    def __repr__(self) -> str:
        """Return the source text that makes this counter."""
        return "SubprocessRuns()" if self._program_name is None else f'SubprocessRuns("{self._program_name}")'


class ProcessWatch:
    """The watch on started processes that all running `SubprocessRuns` counters share.

    It adds one audit hook to Python, and tells each counter when a process of its program starts.

    Docs: architecture/counting.md#subprocessruns
    """

    lock: threading.Lock
    is_hook_added: bool
    program_name_by_tally: dict[Tally, str | None]
    """The program name that each running counter counts, by the tally of the counter.

    `None` stands for every program.
    """

    def __init__(self) -> None:
        """Start without the hook and without counters."""
        # Held to add the hook, so that two counters that start at the same time add it only once.
        self.lock = threading.Lock()
        self.is_hook_added = False
        self.program_name_by_tally = {}

    def start(self, tally: Tally, program_name: str | None) -> None:
        """Count started processes in the tally from now on.

        Args:
            tally: The tally of the counter that starts.
            program_name: The file name of the program to count, or `None` for every program.
        """
        with self.lock:
            if not self.is_hook_added:
                sys.addaudithook(self.count_started_process)
                self.is_hook_added = True
        self.program_name_by_tally[tally] = program_name

    def stop(self, tally: Tally) -> None:
        """Stop counting in the tally.

        Args:
            tally: The tally that `start` got.
        """
        del self.program_name_by_tally[tally]

    def count_started_process(self, event_name: str, event_args: tuple[object, ...]) -> None:
        """Tell each running counter of a process that is about to start.

        Python calls this for every audit event, and an error raised here would reach the code under test.

        Args:
            event_name: The name of the audit event.
            event_args: The arguments of the event. The first one of `subprocess.Popen` is the executable.
        """
        if event_name != "subprocess.Popen" or not self.program_name_by_tally:
            return
        started_program_name = self.extract_program_name(event_args[0])
        # A copy, because another thread may start or stop a counter meanwhile.
        for tally, program_name in self.program_name_by_tally.copy().items():
            if program_name is None or program_name == started_program_name:
                tally.add()

    @staticmethod
    def extract_program_name(executable: object) -> str | None:
        """Return the file name of an executable, or `None` for a value that is no path.

        Args:
            executable: The executable as the caller of `subprocess` gave it, which may be of a wrong type.
        """
        if not isinstance(executable, (str, bytes, os.PathLike)):
            # `subprocess` raises its own error for it right after the event.
            return None
        return os.path.basename(os.fsdecode(executable))


# Module state, because Python cannot remove an audit hook: one hook stays for the life of the process, and it has to
# find the counters that run at the moment.
process_watch = ProcessWatch()
