"""The files and edits a new member brings, decided before anything touches the disk."""

import dataclasses
import pathlib
import tomllib
from collections.abc import Iterable
from typing import ClassVar, Self

from mothership.domain import enums, exceptions
from mothership.domain.models import member_spec, planned_file, values
from mothership.domain.models import workspace as ws


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class MemberPlan:
    """Every file a new member gets, and every existing file that changes.

    Attributes:
        workspace: The workspace the member joins.
        spec: The choices the files are rendered from.
        files: The files to create, relative to the member's directory, sorted by path.
        new_group: Whether the member's group is added to the workspace members, because
            no `[tool.uv.workspace].members` glob covers the member's directory yet.
    """

    workspace: ws.Workspace
    spec: member_spec.MemberSpec
    files: tuple[planned_file.PlannedFile, ...]
    new_group: bool

    PYPROJECT: ClassVar[pathlib.PurePosixPath] = pathlib.PurePosixPath("pyproject.toml")
    """The file that makes a directory a member."""

    @classmethod
    def build(
        cls,
        workspace: ws.Workspace,
        spec: member_spec.MemberSpec,
        rendered: Iterable[planned_file.PlannedFile],
        fallback: Iterable[planned_file.PlannedFile] = (),
    ) -> Self:
        """Complete the rendered template with the member rules, and check the result.

        Every member has a changelog and a scope file: if the template has none, the one
        from `fallback` (mothership's own template) is added.

        Args:
            workspace: The workspace the member joins.
            spec: The choices the files were rendered from.
            rendered: The files rendered from the member template.
            fallback: The files rendered from mothership's own member template.

        Returns:
            The plan, with files sorted by path.

        Raises:
            TemplateError: If the files have no `pyproject.toml`, or it is not valid TOML,
                or its `[project].name` is not the member's name, or it records other
                deploy kinds in `[tool.mothership] deploy`.
        """
        files = {planned.path: planned for planned in rendered}
        release = workspace.release
        for planned in fallback:
            if planned.path in {
                pathlib.PurePosixPath(release.changelog),
                pathlib.PurePosixPath(release.scope_file),
            }:
                files.setdefault(planned.path, planned)
        cls._check_pyproject(files.get(cls.PYPROJECT), spec)
        return cls(
            workspace=workspace,
            spec=spec,
            files=tuple(sorted(files.values(), key=lambda planned: planned.path)),
            new_group=not workspace.covers(spec.path.directory),
        )

    @property
    def directory(self) -> pathlib.Path:
        """The member's directory."""
        return self.workspace.root / self.spec.path.directory

    @property
    def paths(self) -> tuple[pathlib.PurePosixPath, ...]:
        """The planned files, relative to the workspace root."""
        return tuple(self.spec.path.directory / planned.path for planned in self.files)

    @property
    def images_to_update(self) -> tuple[ws.Member, ...]:
        """Existing image members, whose Dockerfiles list every member's files."""
        return tuple(
            member for member in self.workspace.members if enums.DeployKind.IMAGE in member.deploy
        )

    def target(self, planned: planned_file.PlannedFile) -> pathlib.Path:
        """Return the absolute path a planned file is written to.

        Args:
            planned: One of this plan's files.

        Returns:
            The path under the member's directory.
        """
        return self.directory / planned.path

    @classmethod
    def _check_pyproject(
        cls, pyproject: planned_file.PlannedFile | None, spec: member_spec.MemberSpec
    ) -> None:
        """Check that the template made a `pyproject.toml` for this member.

        Args:
            pyproject: The rendered `pyproject.toml`, if the template has one.
            spec: The member, whose name and deploy kinds the file must have.

        Raises:
            TemplateError: If the file is missing, not valid TOML, names another project,
                or records other deploy kinds.
        """
        if pyproject is None:
            msg = "the member template has no pyproject.toml (or pyproject.toml.jinja)"
            raise exceptions.TemplateError(msg)
        try:
            data = tomllib.loads(pyproject.content)
        except tomllib.TOMLDecodeError as exc:
            msg = f"the member template's pyproject.toml is not valid TOML: {exc}"
            raise exceptions.TemplateError(msg) from None
        cls._check_name(data.get("project"), spec.name)
        cls._check_deploy(data.get("tool"), spec.deploy)

    @classmethod
    def _check_name(cls, project: object, name: values.ProjectName) -> None:
        """Check that `[project].name` is the member's name.

        Args:
            project: The `[project]` table, if any.
            name: The member's name.

        Raises:
            TemplateError: If it is missing or another name.
        """
        found = project.get("name") if isinstance(project, dict) else None
        if not cls._names(found, name):
            msg = (
                f"the member template's pyproject.toml must set [project] name to the "
                f"member's name, '{name}' (found {found!r}): use name = \"{{{{ name }}}}\""
            )
            raise exceptions.TemplateError(msg)

    @staticmethod
    def _check_deploy(tool: object, deploy: enums.DeployKind) -> None:
        """Check that `[tool.mothership] deploy`, if the template sets it, is the member's.

        A template may leave it out: mothership records it after writing the member.

        Args:
            tool: The `[tool]` table, if any.
            deploy: The member's deploy kinds.

        Raises:
            TemplateError: If it records other kinds, or is not a list of kinds.
        """
        mothership = tool.get("mothership", {}) if isinstance(tool, dict) else {}
        if isinstance(mothership, dict) and "deploy" not in mothership:
            return
        found = mothership.get("deploy") if isinstance(mothership, dict) else None
        try:
            matches = (
                isinstance(found, list)
                and all(isinstance(item, str) for item in found)
                and enums.DeployKind.parse(found) == deploy
            )
        except exceptions.InvalidValueError:
            matches = False
        if not matches:
            msg = (
                f"the member template's pyproject.toml records another deploy ({found!r}) "
                f"than the member's ({deploy}): use deploy = {{{{ deploy | tojson }}}} "
                "in [tool.mothership], or leave it out"
            )
            raise exceptions.TemplateError(msg)

    @staticmethod
    def _names(found: object, name: values.ProjectName) -> bool:
        """Tell whether a `[project].name` value is a member's name, once normalised.

        Args:
            found: The value in the template's `pyproject.toml`.
            name: The member's name.

        Returns:
            True if it is text that normalises to `name`.
        """
        try:
            return isinstance(found, str) and values.ProjectName.parse(found) == name
        except exceptions.InvalidValueError:
            return False
