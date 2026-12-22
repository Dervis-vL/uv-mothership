"""git, behind the `IVersionControl` port."""

import pathlib

from mothership.adapters.clients.process_runner import ProcessRunner
from mothership.application import results
from mothership.domain import models


class GitClient:
    """Implements `IVersionControl` with the git command line."""

    def __init__(self, runner: ProcessRunner) -> None:
        """Create the client.

        Args:
            runner: Runs the git commands.
        """
        self._runner = runner

    def is_repository(self, path: pathlib.Path) -> bool:
        """Tell whether a path is inside a git work tree.

        Args:
            path: The directory to check.

        Returns:
            True inside a work tree; False outside one or if git is not installed.
        """
        return self._runner.output("git", "rev-parse", "--is-inside-work-tree", cwd=path) == "true"

    def init(self, path: pathlib.Path) -> results.CommandResult:
        """Run `git init` with `main` as the first branch.

        Args:
            path: The directory to initialise.

        Returns:
            git's result.

        Raises:
            ToolNotFoundError: If git is not installed.
        """
        return self._runner.run("git", "init", "--initial-branch=main", cwd=path)

    def author(self, path: pathlib.Path) -> models.Author | None:
        """Return the configured `user.name` and `user.email`.

        Args:
            path: The directory whose git configuration counts.

        Returns:
            The author, or None if no name is set or git is not installed.
        """
        name = self._runner.output("git", "config", "user.name", cwd=path)
        if name is None:
            return None
        email = self._runner.output("git", "config", "user.email", cwd=path)
        return models.Author(name, email or "")

    def repository_url(self, path: pathlib.Path) -> models.RepositoryUrl | None:
        """Return the web address of the `origin` remote.

        Args:
            path: A directory in the repository.

        Returns:
            The address, or None without git, a repository, an `origin` remote, or a
            remote that maps to a web address.
        """
        remote = self._runner.output("git", "remote", "get-url", "origin", cwd=path)
        return None if remote is None else models.RepositoryUrl.from_remote(remote)
