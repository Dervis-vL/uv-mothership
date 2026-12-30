"""Show what the workspace is made of: ``mother show``."""

import pathlib

from mothership.application import ports
from mothership.domain import models


class ShowWorkspaceUseCase:
    """Read the workspace a directory is in, with its members and excluded projects."""

    def __init__(self, *, workspaces: ports.IWorkspaceRepository) -> None:
        """Create the use case.

        Args:
            workspaces: Reads the workspace from its `pyproject.toml` files.
        """
        self._workspaces = workspaces

    def execute(self, start: pathlib.Path) -> models.Workspace:
        """Read the workspace that a directory is in.

        Args:
            start: A directory in the workspace, e.g. the current one.

        Returns:
            The workspace: its groups (`patterns`), members, deployables and excluded
            projects.

        Raises:
            WorkspaceNotFoundError: If the directory is not in a uv workspace.
            ConfigError: If a `pyproject.toml` is not valid TOML or has unknown deploy kinds.
        """
        return self._workspaces.get(self._workspaces.find_root(start))
