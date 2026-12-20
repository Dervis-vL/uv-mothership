"""Tests for `mothership.application.results`."""

import pytest

from mothership.application import results

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(("returncode", "ok"), [(0, True), (1, False)])
def test_command_result_ok_follows_the_exit_code(returncode: int, ok: bool) -> None:
    """A command succeeded exactly when its exit code is 0."""
    # GIVEN an exit code: `returncode`

    # WHEN wrapping it in a result
    result = results.CommandResult(returncode, stderr="boom")

    # THEN the result is ok only for exit code 0
    assert result.ok is ok
