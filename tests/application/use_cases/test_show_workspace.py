"""Tests for `mothership.application.use_cases.show_workspace`, with an in-memory repository."""

import pathlib

import pytest

from mothership.application.use_cases import show_workspace
from mothership.domain import enums, models

pytestmark = pytest.mark.unit

NOSTROMO = models.Workspace(
    root=pathlib.Path("/nostromo"),
    patterns=("apps/*",),
    members=(models.Member(models.ProjectName("web"), pathlib.PurePosixPath("apps/web")),),
)


class FakeWorkspaces:
    """In-memory `IWorkspaceRepository` that holds one workspace and refuses every edit."""

    def __init__(self) -> None:
        """Hold the workspace that every directory belongs to."""
        self.searched: list[pathlib.Path] = []

    def find_root(self, start: pathlib.Path) -> pathlib.Path:
        """Record the search and return the workspace's root."""
        self.searched.append(start)
        return NOSTROMO.root

    def get(self, root: pathlib.Path) -> models.Workspace:
        """Return the workspace, which must be the one at `root`."""
        assert root == NOSTROMO.root
        return NOSTROMO

    def add_group(self, workspace: models.Workspace, group: str) -> None:
        """Not used: show edits nothing."""
        raise NotImplementedError(workspace, group)

    def record_deploy(
        self, workspace: models.Workspace, path: pathlib.PurePosixPath, deploy: enums.DeployKind
    ) -> None:
        """Not used: show edits nothing."""
        raise NotImplementedError(workspace, path, deploy)

    def add_dependency(
        self, workspace: models.Workspace, member: models.Member, dependency: models.ProjectName
    ) -> None:
        """Not used: show edits nothing."""
        raise NotImplementedError(workspace, member, dependency)


def test_show_reads_the_workspace_a_directory_is_in() -> None:
    """The workspace is found from the given directory and read as it is, without edits."""
    # GIVEN a repository with the nostromo workspace
    workspaces = FakeWorkspaces()
    use_case = show_workspace.ShowWorkspaceUseCase(workspaces=workspaces)
    start = pathlib.Path("/nostromo/apps/web/src")

    # WHEN showing the workspace from a directory inside it
    workspace = use_case.execute(start)

    # THEN the root was searched from there, and the workspace returned
    assert workspaces.searched == [start]
    assert workspace is NOSTROMO
