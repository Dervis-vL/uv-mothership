"""Run external tools, shared by every adapter that wraps a command line tool."""

import pathlib
import shutil
import subprocess

from mothership.application import results
from mothership.domain import exceptions


class ProcessRunner:
    """Runs a command with a fixed argument list, never through a shell.

    Internal use to the adapters: inject it into a tool client, never use it directly.
    """

    def run(self, *args: str, cwd: pathlib.Path | None = None) -> results.CommandResult:
        """Run a command and capture its output.

        Args:
            *args: The executable followed by its arguments.
            cwd: The working directory, or None for the current one.

        Returns:
            The command's exit code and output.

        Raises:
            ToolNotFoundError: If the executable is not on the PATH.
        """
        executable = shutil.which(args[0])
        if executable is None:
            raise exceptions.ToolNotFoundError(args[0])
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [executable, *args[1:]], cwd=cwd, capture_output=True, text=True, check=False
        )
        return results.CommandResult(completed.returncode, completed.stdout, completed.stderr)

    def output(self, *args: str, cwd: pathlib.Path | None = None) -> str | None:
        """Run a command for its answer, treating any failure as "no answer".

        Args:
            *args: The executable followed by its arguments.
            cwd: The working directory, or None for the current one.

        Returns:
            The stripped standard output, or None if the tool is missing, failed or
            printed nothing.
        """
        try:
            result = self.run(*args, cwd=cwd)
        except exceptions.ToolNotFoundError:
            return None
        if not result.ok:
            return None
        return result.stdout.strip() or None
