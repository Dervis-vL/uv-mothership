"""Tests for `mothership.application.results`."""

from collections.abc import Callable

import pytest

from mothership.application import results
from mothership.domain import enums, exceptions

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(("returncode", "ok"), [(0, True), (1, False)])
def test_command_result_ok_follows_the_exit_code(returncode: int, ok: bool) -> None:
    """A command succeeded exactly when its exit code is 0."""
    # GIVEN an exit code: `returncode`

    # WHEN wrapping it in a result
    result = results.CommandResult(returncode, stderr="boom")

    # THEN the result is ok only for exit code 0
    assert result.ok is ok


def _missing_tool() -> results.CommandResult:
    """Raise as if the tool were not installed."""
    raise exceptions.ToolNotFoundError("uv")


@pytest.mark.parametrize(
    ("step", "expected"),
    [
        (lambda: results.CommandResult(0), results.StepResult(enums.StepStatus.DONE)),
        (
            lambda: results.CommandResult(1, stderr=" offline \n"),
            results.StepResult(enums.StepStatus.FAILED, "offline"),
        ),
        (_missing_tool, results.StepResult(enums.StepStatus.TOOL_MISSING)),
    ],
    ids=["done", "failed", "missing"],
)
def test_step_result_of_an_optional_step(
    step: Callable[[], results.CommandResult], expected: results.StepResult
) -> None:
    """An optional step is done, failed with the tool's error output, or missing its tool."""
    # GIVEN a step that succeeds, fails or lacks its tool: `step`

    # WHEN running it as an optional step
    outcome = results.StepResult.of(step)

    # THEN its outcome is a result, never an exception
    assert outcome == expected
