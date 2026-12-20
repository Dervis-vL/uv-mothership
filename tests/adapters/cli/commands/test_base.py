"""Tests for `mothership.adapters.cli.commands.base`."""

import io

import pytest
import typer
from rich import console

from mothership import factories
from mothership.adapters.cli import console_output
from mothership.adapters.cli.commands import base
from mothership.domain import exceptions

pytestmark = pytest.mark.unit


@pytest.fixture
def stderr() -> io.StringIO:
    """Capture what the command prints as an error."""
    return io.StringIO()


@pytest.fixture
def command(stderr: io.StringIO) -> base.CliCommand:
    """A bare command that prints errors into `stderr`."""
    output = console_output.ConsoleOutput(
        console.Console(file=io.StringIO()), console.Console(file=stderr)
    )
    return base.CliCommand(factories.UseCaseFactory(), output)


def test_a_mothership_error_becomes_a_message_and_exit_code_1(
    command: base.CliCommand, stderr: io.StringIO
) -> None:
    """A `MothershipError` is printed as an error and ends the command with exit code 1."""
    # GIVEN a known mothership error
    error = exceptions.MothershipError("Special Order 937: crew expendable")

    # WHEN it is raised inside the command's error handling
    with pytest.raises(typer.Exit) as exc, command._handling_errors():
        raise error

    # THEN the command exits with code 1 and prints the message
    assert exc.value.exit_code == 1
    assert stderr.getvalue() == "✗ Special Order 937: crew expendable\n"


def test_other_errors_pass_through(command: base.CliCommand, stderr: io.StringIO) -> None:
    """An unexpected error is not swallowed: it surfaces with its traceback."""
    # GIVEN an unexpected error
    error = RuntimeError("hull breach")

    # WHEN it is raised inside the command's error handling
    with pytest.raises(RuntimeError) as exc, command._handling_errors():
        raise error

    # THEN the same error comes out and nothing is printed
    assert exc.value is error
    assert stderr.getvalue() == ""
