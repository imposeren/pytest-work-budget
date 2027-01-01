"""Counting the processes that a block starts, with real processes.

Docs: architecture/counting.md#subprocessruns
"""

import asyncio
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from pytest_work_budget import SubprocessRuns, WorkLimit, work_budget
from pytest_work_budget._internal.counting_block import CountingBlock

PROCESS_TIMEOUT_S = 60


# ---- Main cases ----


@pytest.mark.main_case
@pytest.mark.parametrize(
    "program",
    [
        pytest.param("sh", id="name"),
        pytest.param("/bin/sh", id="path as text"),
        pytest.param(Path("/bin/sh"), id="Path"),
        pytest.param(b"/bin/sh", id="bytes"),
    ],
)
def test_process_counts_under_file_name_of_its_program(program: str | bytes | Path):
    counters = [SubprocessRuns(), SubprocessRuns("sh"), SubprocessRuns("s"), SubprocessRuns("SH")]

    with CountingBlock(counters) as block:
        subprocess.run([program, "-c", ":"], check=True, timeout=PROCESS_TIMEOUT_S)

    assert block.counts == (1, 1, 0, 0)


@pytest.mark.main_case
def test_each_program_has_its_own_count():
    python_name = Path(sys.executable).name

    with CountingBlock([SubprocessRuns(), SubprocessRuns("sh"), SubprocessRuns(python_name)]) as block:
        subprocess.run([sys.executable, "-c", ""], check=True, timeout=PROCESS_TIMEOUT_S)
        subprocess.run(["sh", "-c", ":"], check=True, timeout=PROCESS_TIMEOUT_S)
        subprocess.run(["sh", "-c", ":"], check=True, timeout=PROCESS_TIMEOUT_S)

    assert block.counts == (3, 2, 1)


@pytest.mark.main_case
def test_shell_command_counts_as_shell():
    with CountingBlock([SubprocessRuns(), SubprocessRuns("sh"), SubprocessRuns("env")]) as block:
        subprocess.run("env; env", shell=True, check=True, stdout=subprocess.DEVNULL, timeout=PROCESS_TIMEOUT_S)

    assert block.counts == (1, 1, 0)


@pytest.mark.main_case
def test_asyncio_process_counts():
    async def run_shell() -> None:
        process = await asyncio.create_subprocess_exec("sh", "-c", ":")
        await asyncio.wait_for(process.wait(), PROCESS_TIMEOUT_S)

    with CountingBlock([SubprocessRuns("sh")]) as block:
        asyncio.run(run_shell())

    assert block.counts == (1,)


@pytest.mark.main_case
def test_process_started_from_other_thread_counts():
    with CountingBlock([SubprocessRuns("sh")]) as block, ThreadPoolExecutor(max_workers=1) as executor:
        executor.submit(subprocess.run, ["sh", "-c", ":"], check=True, timeout=PROCESS_TIMEOUT_S).result()

    assert block.counts == (1,)


@pytest.mark.main_case
def test_program_that_is_not_installed_counts():
    with (
        CountingBlock([SubprocessRuns(), SubprocessRuns("no-such-program")]) as block,
        pytest.raises(FileNotFoundError),
    ):
        subprocess.run(["no-such-program"], check=True, timeout=PROCESS_TIMEOUT_S)

    assert block.counts == (1, 1)


@pytest.mark.main_case
def test_nested_blocks_count_one_counter_for_themselves():
    counter = SubprocessRuns("sh")

    with CountingBlock([counter]) as outer_block:
        with CountingBlock([counter]) as inner_block:
            subprocess.run(["sh", "-c", ":"], check=True, timeout=PROCESS_TIMEOUT_S)
        subprocess.run(["sh", "-c", ":"], check=True, timeout=PROCESS_TIMEOUT_S)
    subprocess.run(["sh", "-c", ":"], check=True, timeout=PROCESS_TIMEOUT_S)

    assert outer_block.counts == (2,)
    assert inner_block.counts == (1,)


@pytest.mark.main_case
@pytest.mark.parametrize(
    ("limit", "message"),
    [
        pytest.param(
            SubprocessRuns("sh") <= 0,
            "sh subprocess runs: counted 1, the budget allows at most 0.",
            id="one program",
        ),
        pytest.param(
            SubprocessRuns() == 2 * SubprocessRuns("sh"),
            "subprocess runs: counted 1, the budget asks for exactly 2 "
            '(`2 * SubprocessRuns("sh")`, with a count of 1).',
            id="every program, against one",
        ),
        pytest.param(
            SubprocessRuns("sh") == SubprocessRuns() + 1,
            "sh subprocess runs: counted 1, the budget asks for exactly 2 (`SubprocessRuns() + 1`, with a count of 1).",
            id="one program, against every",
        ),
    ],
)
def test_budget_failure_names_program(limit: WorkLimit, message: str):
    with pytest.raises(pytest.fail.Exception) as error_info, work_budget(limit):
        subprocess.run(["sh", "-c", ":"], check=True, timeout=PROCESS_TIMEOUT_S)

    assert str(error_info.value) == message


# ---- Side cases ----


@pytest.mark.side_case
def test_process_started_without_subprocess_module_is_not_counted():
    with CountingBlock([SubprocessRuns()]) as block:
        exit_status = os.system(":")

    assert exit_status == 0
    assert block.counts == (0,)


@pytest.mark.side_case
def test_program_of_wrong_type_keeps_error_of_subprocess():
    wrong_command: Any = [8]

    with CountingBlock([SubprocessRuns(), SubprocessRuns("sh")]) as block, pytest.raises(TypeError) as error_info:
        subprocess.run(wrong_command, check=True, timeout=PROCESS_TIMEOUT_S)

    # The error comes from `subprocess` itself, and not from the audit hook of the package.
    assert Path(error_info.traceback[-1].path).name != "subprocess_runs.py"
    assert block.counts == (1, 0)


@pytest.mark.side_case
@pytest.mark.parametrize(
    ("program_name", "message"),
    [
        pytest.param(
            "",
            "The program of SubprocessRuns must be a file name such as \"git\", without a path, but got ''.",
            id="empty",
        ),
        pytest.param(
            "/bin/git",
            "The program of SubprocessRuns must be a file name such as \"git\", without a path, but got '/bin/git'.",
            id="path",
        ),
        pytest.param(
            ["git"],
            "The program of SubprocessRuns must be a file name such as \"git\", without a path, but got ['git'].",
            id="list",
        ),
        pytest.param(
            b"git",
            "The program of SubprocessRuns must be a file name such as \"git\", without a path, but got b'git'.",
            id="bytes",
        ),
    ],
)
def test_program_name_that_never_matches_is_refused(program_name: Any, message: str):
    with pytest.raises(ValueError) as error_info:
        SubprocessRuns(program_name)

    assert str(error_info.value) == message
