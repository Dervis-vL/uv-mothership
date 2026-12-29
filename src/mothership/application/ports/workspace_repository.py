"""Port for the workspace as stored in its `pyproject.toml` files."""

import pathlib
from typing import Protocol

from mothership.domain import enums, models


class IWorkspaceRepository(Protocol):
    """Reads a workspace and its members, and makes the edits a new member needs."""

    def find_root(self, start: pathlib.Path) -> pathlib.Path:
        """Find the workspace root: the nearest directory up with `[tool.uv.workspace]`.

        Args:
            start: The directory to start from, e.g. the current one.

        Returns:
            The workspace root.

        Raises:
            WorkspaceNotFoundError: If neither `start` nor a parent is a workspace root.
            ConfigError: If a `pyproject.toml` on the way is not valid TOML.
        """
        ...

    def get(self, root: pathlib.Path) -> models.Workspace:
        """Read a workspace: its configuration and the members on disk.

        Args:
            root: The workspace root.

        Returns:
            The workspace.

        Raises:
            ConfigError: If a `pyproject.toml` is not valid TOML.
        """
        ...

    def add_group(self, workspace: models.Workspace, group: str) -> None:
        """Make a group directory a member location: `<group>/*` in the members globs.

        Also adds the group to the root pytest `testpaths`, if those are set.

        Args:
            workspace: The workspace.
            group: The group directory, e.g. `tools`.
        """
        ...

    def record_deploy(
        self, workspace: models.Workspace, path: pathlib.PurePosixPath, deploy: enums.DeployKind
    ) -> None:
        """Record how a member is deployed: `[tool.mothership] deploy` in its pyproject.toml.

        Args:
            workspace: The workspace.
            path: The member's directory, relative to the root.
            deploy: Its deploy kinds.
        """
        ...

    def add_dependency(
        self, workspace: models.Workspace, member: models.Member, dependency: models.ProjectName
    ) -> None:
        """Make a member depend on another member, resolved from the workspace.

        Args:
            workspace: The workspace.
            member: The member that gets the dependency.
            dependency: The member it depends on.
        """
        ...
