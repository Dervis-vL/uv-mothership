"""What every CLI command shares."""

import contextlib as ctl
from collections.abc import Generator

import typer

from mothership import factories
from mothership.adapters.cli import console_output
from mothership.domain import exceptions


class CliCommand:
    """Base for CLI commands: holds the factory and output, and handles known errors."""

    def __init__(
        self, factory: factories.UseCaseFactory, output: console_output.ConsoleOutput
    ) -> None:
        """Create the command.

        Args:
            factory: Builds the use cases the command calls.
            output: Where the command prints.
        """
        self._factory = factory
        self._output = output

    @ctl.contextmanager
    def _handling_errors(self) -> Generator[None]:
        """Turn a `MothershipError` into a red message and exit code 1.

        Yields:
            Nothing; wrap the command's body in this context.

        Raises:
            typer.Exit: With code 1, after printing the error.
        """
        try:
            yield
        except exceptions.MothershipError as exc:
            self._output.error(str(exc))
            raise typer.Exit(1) from None
