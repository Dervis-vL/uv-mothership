"""The files a scaffold will create, decided before anything touches the disk."""

import pathlib
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Self

from mothership.domain import constants
from mothership.domain.models import workspace_spec as ws_spec


@dataclass(frozen=True, slots=True)
class PlannedFile:
    """A file to create, relative to the target directory.

    Attributes:
        path: Where the file goes, relative to the target directory.
        content: The file's text.
    """

    path: pathlib.PurePosixPath
    content: str = ""


@dataclass(frozen=True, slots=True)
class ScaffoldPlan:
    """Every file a directory gets, plus where they go.

    Attributes:
        root: The target directory.
        spec: The choices the files are rendered from.
        files: The files to create, sorted by path.
    """

    root: pathlib.Path
    spec: ws_spec.WorkspaceSpec
    files: tuple[PlannedFile, ...]

    @classmethod
    def for_workspace(
        cls, root: pathlib.Path, spec: ws_spec.WorkspaceSpec, rendered: Iterable[PlannedFile]
    ) -> Self:
        """Complete the rendered templates with the workspace's own rules.

        Every member group gets a `.gitkeep`, so the empty directories reach git before
        the first member lands.

        Args:
            root: The target directory.
            spec: The choices the files were rendered from.
            rendered: The files rendered from the workspace templates.

        Returns:
            The plan, with files sorted by path.
        """
        placeholders = (
            PlannedFile(pathlib.PurePosixPath(group) / constants.GITKEEP) for group in spec.groups
        )
        files = sorted([*rendered, *placeholders], key=lambda planned: planned.path)
        return cls(root=root, spec=spec, files=tuple(files))

    @property
    def paths(self) -> tuple[pathlib.PurePosixPath, ...]:
        """The relative paths of all planned files."""
        return tuple(planned.path for planned in self.files)

    def target(self, planned: PlannedFile) -> pathlib.Path:
        """Return the absolute path a planned file is written to.

        Args:
            planned: One of this plan's files.

        Returns:
            The path under `root`.
        """
        return self.root / planned.path
