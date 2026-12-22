"""Port for the version control system (git)."""

import pathlib
from typing import Protocol

from mothership.application import results
from mothership.domain import models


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

    def author(self, path: pathlib.Path) -> models.Author | None:
        """Return who commits in a directory, to credit as a new member's author.

        Args:
            path: The directory whose configuration counts.

        Returns:
            The configured author, or None if no name is set or the tool is not installed.
        """
        ...

    def repository_url(self, path: pathlib.Path) -> models.RepositoryUrl | None:
        """Return the web address of the repository a directory is in.

        Args:
            path: A directory in the repository.

        Returns:
            The address of the `origin` remote, or None if there is none, it cannot be
            turned into a web address, or the tool is not installed.
        """
        ...
