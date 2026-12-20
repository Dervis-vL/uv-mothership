"""Port for the package manager (uv)."""

import pathlib
from typing import Protocol

from mothership.application import results


class IPackageManager(Protocol):
    """The package manager that locks and installs the workspace."""

    def version(self) -> str | None:
        """Return the installed version, e.g. `"0.13.15"`.

        Returns:
            The version, or None if the tool is missing or its version is unknown.
        """
        ...

    def sync(self, path: pathlib.Path) -> results.CommandResult:
        """Lock and install the workspace at a path.

        Args:
            path: The workspace root.

        Returns:
            The tool's result.

        Raises:
            ToolNotFoundError: If the tool is not installed.
        """
        ...
