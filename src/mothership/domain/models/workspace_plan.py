"""The files `init` will create for a new workspace, decided before anything touches the disk."""

import dataclasses
import pathlib
from collections.abc import Iterable
from typing import Self

from mothership.domain import constants
from mothership.domain.models import planned_file
from mothership.domain.models import workspace_spec as ws_spec


@dataclasses.dataclass(frozen=True, slots=True)
class WorkspacePlan:
    """Every file a new workspace root gets, plus where they go.

    Attributes:
        root: The target directory.
        spec: The choices the files are rendered from.
        files: The files to create, sorted by path.
    """

    root: pathlib.Path
    spec: ws_spec.WorkspaceSpec
    files: tuple[planned_file.PlannedFile, ...]

    @classmethod
    def build(
        cls,
        root: pathlib.Path,
        spec: ws_spec.WorkspaceSpec,
        rendered: Iterable[planned_file.PlannedFile],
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
            planned_file.PlannedFile(pathlib.PurePosixPath(group) / constants.GITKEEP)
            for group in spec.groups
        )
        files = sorted([*rendered, *placeholders], key=lambda planned: planned.path)
        return cls(root=root, spec=spec, files=tuple(files))

    @property
    def paths(self) -> tuple[pathlib.PurePosixPath, ...]:
        """The relative paths of all planned files."""
        return tuple(planned.path for planned in self.files)

    def target(self, planned: planned_file.PlannedFile) -> pathlib.Path:
        """Return the absolute path a planned file is written to.

        Args:
            planned: One of this plan's files.

        Returns:
            The path under `root`.
        """
        return self.root / planned.path
