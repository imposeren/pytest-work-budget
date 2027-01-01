"""Running test files that a test wrote with `pytester`."""

import pytest


def run_sample_tests(pytester: pytest.Pytester, *options: str) -> pytest.RunResult:
    """Run the test file that the test wrote, without the plugin for async tests.

    A run in this process inherits `filterwarnings = error`, so a warning in the sample is an error.

    Args:
        pytester: The fixture of the test, which holds the test file.
        options: More command line options of `pytest`.
    """
    # The sample has no configuration file, and the plugin warns when its option for the loop scope is not set there.
    # With the oldest tested pytest, that warning is an error and ends the run.
    return pytester.runpytest_inprocess("-p", "no:asyncio", *options)
