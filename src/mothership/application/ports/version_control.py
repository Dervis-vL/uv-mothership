"""Port for the version control system (git)."""

import pathlib
from typing import Protocol

from mothership.application import results


class IVersionControl(Protocol):
    """The version control system a workspace lives in."""

    def is_repository(self, path: pathlib.Path) -> bool:
        """Tell whether a path is inside a repository.

        Args:
            path: The directory to check.

        Returns:
            True if the path is inside a repository; False if not, or if the tool is
            not installed.
        """
        ...

    def init(self, path: pathlib.Path) -> results.CommandResult:
        """Create a new repository with `main` as the first branch.

        Args:
            path: The directory to initialise.

        Returns:
            The tool's result.

        Raises:
            ToolNotFoundError: If the tool is not installed.
        """
        ...
