"""uv, behind the `IPackageManager` port."""

import pathlib
import re
from typing import ClassVar

from mothership.adapters.clients.process_runner import ProcessRunner
from mothership.application import results


class UvClient:
    """Implements `IPackageManager` with the uv command line."""

    _VERSION: ClassVar[re.Pattern[str]] = re.compile(r"\d+\.\d+\.\d+")

    def __init__(self, runner: ProcessRunner) -> None:
        """Create the client.

        Args:
            runner: Runs the uv commands.
        """
        self._runner = runner

    def version(self) -> str | None:
        """Return the installed uv version, e.g. `"0.13.15"`.

        Returns:
            The version, or None if uv is missing or prints no version number.
        """
        match = self._VERSION.search(self._runner.output("uv", "--version") or "")
        return match.group(0) if match else None

    def sync(self, path: pathlib.Path) -> results.CommandResult:
        """Run `uv sync` to lock and install the workspace.

        Args:
            path: The workspace root.

        Returns:
            uv's result.

        Raises:
            ToolNotFoundError: If uv is not installed.
        """
        return self._runner.run("uv", "sync", cwd=path)
