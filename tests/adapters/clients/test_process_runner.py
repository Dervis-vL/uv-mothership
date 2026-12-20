"""Tests for `mothership.adapters.clients.process_runner`, against the real git."""

import pathlib

import pytest

from mothership.adapters.clients import process_runner
from mothership.domain import exceptions

pytestmark = pytest.mark.unit

MISSING = "mothership-no-such-tool-xenomorph"


def test_run_captures_output(tmp_path: pathlib.Path) -> None:
    """A command's exit code and standard output are captured."""
    # GIVEN a runner for real programs
    runner = process_runner.ProcessRunner()

    # WHEN running `git --version`
    result = runner.run("git", "--version", cwd=tmp_path)

    # THEN it succeeded and its output was captured
    assert result.ok
    assert result.stdout.startswith("git version")


def test_run_raises_for_a_missing_tool() -> None:
    """Running a tool that is not on the PATH raises `ToolNotFoundError`."""
    # GIVEN a runner for real programs
    runner = process_runner.ProcessRunner()

    # WHEN running a program that does not exist
    with pytest.raises(exceptions.ToolNotFoundError) as exc:
        runner.run(MISSING)

    # THEN the error names the missing program
    assert str(exc.value) == f"{MISSING} not found"


def test_output_is_the_stripped_answer() -> None:
    """`output` returns what the command printed, without surrounding whitespace."""
    # GIVEN a runner for real programs
    runner = process_runner.ProcessRunner()

    # WHEN asking `git --version` for its answer
    answer = runner.output("git", "--version")

    # THEN the answer is git's version line
    assert (answer or "").startswith("git version")


@pytest.mark.parametrize(
    "args",
    [
        (MISSING,),  # tool missing
        ("git", "no-such-subcommand"),  # tool failed
        ("git", "config", "--get", "mothership.unset"),  # failed, no output
    ],
)
def test_output_is_none_without_an_answer(args: tuple[str, ...]) -> None:
    """A missing tool or a failing command means "no answer", never an error."""
    # GIVEN a command that gives no answer: `args`
    runner = process_runner.ProcessRunner()

    # WHEN asking for its answer
    answer = runner.output(*args)

    # THEN there is none
    assert answer is None


def test_output_is_none_when_nothing_is_printed(tmp_path: pathlib.Path) -> None:
    """A command that succeeds silently also means "no answer"."""
    # GIVEN a command that succeeds silently
    runner = process_runner.ProcessRunner()

    # WHEN asking for its answer
    answer = runner.output("git", "init", "--quiet", cwd=tmp_path)

    # THEN there is none
    assert answer is None
