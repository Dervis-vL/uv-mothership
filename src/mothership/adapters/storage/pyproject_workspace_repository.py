"""The workspace as stored in `pyproject.toml` files, behind the `IWorkspaceRepository` port.

Reading uses `tomllib`; editing uses `tomlkit`, which keeps the rest of a file (comments,
order, formatting) exactly as it was.
"""

import dataclasses
import pathlib
import re
import tomllib
from collections.abc import MutableMapping
from typing import Any, ClassVar

import tomlkit
from tomlkit import items

from mothership.domain import constants, enums, exceptions, models

type _Table = MutableMapping[str, Any]
"""A TOML table while editing with tomlkit."""


class PyprojectWorkspaceRepository:
    """Implements `IWorkspaceRepository` on the workspace's `pyproject.toml` files."""

    _RELEASE_KEYS: ClassVar[dict[str, str]] = {
        "scope-file": "scope_file",
        "scope-variable": "scope_variable",
        "changelog": "changelog",
        "tag-format": "tag_format",
    }
    """`[tool.mothership.release]` keys and the `ReleaseConfig` fields they set."""

    _VERSION: ClassVar[re.Pattern[str]] = re.compile(r"\d+\.\d+")
    _NOT_IN_NAME: ClassVar[re.Pattern[str]] = re.compile(r"[^A-Za-z0-9._-]")
    _SEPARATORS: ClassVar[re.Pattern[str]] = re.compile(r"[-_.]+")

    def find_root(self, start: pathlib.Path) -> pathlib.Path:
        """Find the nearest directory, from `start` up, with `[tool.uv.workspace]`.

        Args:
            start: The directory to start from.

        Returns:
            The workspace root.

        Raises:
            WorkspaceNotFoundError: If there is none.
            ConfigError: If a `pyproject.toml` on the way is not valid TOML.
        """
        start = start.resolve()
        for directory in (start, *start.parents):
            pyproject = directory / constants.PYPROJECT
            if pyproject.is_file() and "workspace" in self._tool(self._read(pyproject), "uv"):
                return directory
        raise exceptions.WorkspaceNotFoundError(start)

    def get(self, root: pathlib.Path) -> models.Workspace:
        """Read the workspace's configuration and find its members on disk.

        Args:
            root: The workspace root.

        Returns:
            The workspace.

        Raises:
            ConfigError: If a `pyproject.toml` is not valid TOML.
        """
        data = self._read(root / constants.PYPROJECT)
        workspace = self._tool(data, "uv").get("workspace", {})
        mothership = self._tool(data, "mothership")
        release = mothership.get("release", {})
        templates = mothership.get("new", {}).get("templates")
        config = root / constants.PYPROJECT
        found = models.Workspace(
            root=root,
            patterns=tuple(workspace.get("members", ())),
            exclude=tuple(workspace.get("exclude", ())),
            python=self._python(root) or str(constants.PYTHON_OPTION.default),
            release=models.ReleaseConfig(
                **{
                    field: str(release[key])
                    for key, field in self._RELEASE_KEYS.items()
                    if key in release
                }
            ),
            groups=tuple(
                self._group(name, table, config)
                for name, table in mothership.get("groups", {}).items()
            ),
            templates=None if templates is None else pathlib.PurePosixPath(templates),
        )
        members = self._projects(found, excluded=False)
        return dataclasses.replace(
            found, members=members, excluded=self._projects(found, excluded=True)
        )

    def add_group(self, workspace: models.Workspace, group: str) -> None:
        """Add `<group>/*` to the workspace members, and the group to pytest's `testpaths`.

        Args:
            workspace: The workspace.
            group: The group directory, e.g. `tools`.
        """
        path = workspace.root / constants.PYPROJECT
        document = tomlkit.parse(path.read_text(encoding="utf-8"))
        uv_workspace = self._table(self._table(self._table(document, "tool"), "uv"), "workspace")
        self._array(uv_workspace, "members").append(f"{group}/*")
        tool = self._table(document, "tool")
        pytest = tool.get("pytest", {})
        testpaths = pytest.get("testpaths", pytest.get("ini_options", {}).get("testpaths"))
        if isinstance(testpaths, list) and group not in testpaths:
            testpaths.append(group)
        path.write_text(tomlkit.dumps(document), encoding="utf-8")

    def record_deploy(
        self, workspace: models.Workspace, path: pathlib.PurePosixPath, deploy: enums.DeployKind
    ) -> None:
        """Set `[tool.mothership] deploy` in a member's pyproject.toml; unchanged if it is set.

        Args:
            workspace: The workspace.
            path: The member's directory, relative to the root.
            deploy: Its deploy kinds.
        """
        file = workspace.root / path / constants.PYPROJECT
        document = tomlkit.parse(file.read_text(encoding="utf-8"))
        mothership = self._table(self._table(document, "tool"), "mothership", super_table=False)
        kinds = deploy.labels
        if mothership.get("deploy") != kinds:
            mothership["deploy"] = kinds
            file.write_text(tomlkit.dumps(document), encoding="utf-8")

    def add_dependency(
        self, workspace: models.Workspace, member: models.Member, dependency: models.ProjectName
    ) -> None:
        """Add a dependency to `[project].dependencies`, sourced from the workspace.

        Args:
            workspace: The workspace.
            member: The member that gets the dependency.
            dependency: The member it depends on.
        """
        path = workspace.root / member.path / constants.PYPROJECT
        document = tomlkit.parse(path.read_text(encoding="utf-8"))
        dependencies = self._array(self._table(document, "project"), "dependencies")
        if dependency.value not in {self._requirement_name(item) for item in dependencies}:
            dependencies.append(dependency.value)
        uv = self._table(self._table(document, "tool"), "uv")
        sources = self._table(uv, "sources", super_table=False)
        sources[dependency.value] = tomlkit.parse("source = { workspace = true }\n")["source"]
        path.write_text(tomlkit.dumps(document), encoding="utf-8")

    def _projects(
        self, workspace: models.Workspace, *, excluded: bool
    ) -> tuple[models.Member, ...]:
        """Find the projects the `members` globs match: directories with a named `[project]`.

        Args:
            workspace: The workspace, without members yet.
            excluded: False for the members, True for the projects `exclude` takes out.

        Returns:
            The projects, sorted by path.
        """
        found: dict[pathlib.PurePosixPath, models.Member] = {}
        for pattern in workspace.patterns:
            for directory in workspace.root.glob(pattern):
                path = pathlib.PurePosixPath(directory.relative_to(workspace.root).as_posix())
                pyproject = directory / constants.PYPROJECT
                if workspace.excludes(path) is excluded and pyproject.is_file():
                    member = self._member(path, pyproject)
                    if member is not None:
                        found[path] = member
        return tuple(found[path] for path in sorted(found))

    def _member(self, path: pathlib.PurePosixPath, pyproject: pathlib.Path) -> models.Member | None:
        """Read one project: its name, version and deploy kinds.

        Args:
            path: Its directory relative to the root.
            pyproject: Its `pyproject.toml`.

        Returns:
            The project, or None if it has no `[project].name`.

        Raises:
            ConfigError: If the file is not valid TOML, or its deploy kinds are unknown.
        """
        data = self._read(pyproject)
        project = data.get("project", {})
        name = project.get("name")
        if not isinstance(name, str):
            return None
        version = project.get("version")
        deploy = self._tool(data, "mothership").get("deploy", [])
        return models.Member(
            models.ProjectName.parse(name),
            path,
            self._deploy(deploy, pyproject),
            version=version if isinstance(version, str) else None,
        )

    @classmethod
    def _group(cls, name: str, table: object, where: pathlib.Path) -> models.Group:
        """Read a group's settings: `<name> = { deploy = [...] }`.

        Args:
            name: The group directory.
            table: The group's value as found.
            where: The file it is in, for the error message.

        Returns:
            The group; deployed as none if the table has no `deploy`.

        Raises:
            ConfigError: If the name cannot be a group directory, or the value is not a
                table with a list of known kinds.
        """
        raw = table.get("deploy", []) if isinstance(table, dict) else table
        deploy = cls._deploy(raw, where)
        try:
            return models.Group(name, deploy)
        except exceptions.InvalidValueError as exc:
            msg = f"{where}: [tool.mothership.groups] {exc}"
            raise exceptions.ConfigError(msg) from None

    @staticmethod
    def _deploy(raw: object, where: pathlib.Path) -> enums.DeployKind:
        """Read a `deploy` setting: a list of deploy kinds.

        Args:
            raw: The value as found.
            where: The file it is in, for the error message.

        Returns:
            The deploy kinds.

        Raises:
            ConfigError: If it is not a list of known deploy kinds.
        """
        if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
            msg = f'{where}: deploy must be a list such as ["image"], found {raw!r}'
            raise exceptions.ConfigError(msg)
        try:
            return enums.DeployKind.parse(raw)
        except exceptions.InvalidValueError as exc:
            msg = f"{where}: {exc}"
            raise exceptions.ConfigError(msg) from None

    def _python(self, root: pathlib.Path) -> str | None:
        """Read the `major.minor` Python version from `.python-version`.

        Args:
            root: The workspace root.

        Returns:
            E.g. `3.14`, or None if the file is missing or holds no version.
        """
        path = root / constants.PYTHON_VERSION
        if not path.is_file():
            return None
        match = self._VERSION.search(path.read_text(encoding="utf-8"))
        return None if match is None else match.group(0)

    @classmethod
    def _requirement_name(cls, requirement: object) -> str:
        """Return the PEP 503 normalised project name a dependency string requires.

        Args:
            requirement: A `[project].dependencies` item, e.g. `"Data_Utils[fast]>=1"`.

        Returns:
            The normalised name, e.g. `data-utils`.
        """
        name = cls._NOT_IN_NAME.split(str(requirement).strip(), maxsplit=1)[0]
        return cls._SEPARATORS.sub("-", name).lower()

    @staticmethod
    def _read(path: pathlib.Path) -> dict[str, Any]:
        """Parse a TOML file.

        Args:
            path: The file.

        Returns:
            Its data.

        Raises:
            ConfigError: If it is not valid TOML.
        """
        try:
            return tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            msg = f"{path} is not valid TOML: {exc}"
            raise exceptions.ConfigError(msg) from None

    @staticmethod
    def _tool(data: dict[str, Any], name: str) -> dict[str, Any]:
        """Return one `[tool.<name>]` table.

        Args:
            data: A parsed `pyproject.toml`.
            name: The tool, e.g. `uv`.

        Returns:
            The table, or an empty one.
        """
        return data.get("tool", {}).get(name, {})

    @staticmethod
    def _table(parent: _Table, key: str, *, super_table: bool = True) -> _Table:
        """Return a table of a tomlkit document, adding it if missing.

        A new parent table is a super table, so `[tool.uv.sources]` is written without
        empty `[tool]` and `[tool.uv]` headers.

        Args:
            parent: The document or table.
            key: The table's key.
            super_table: Whether a new table only holds other tables.

        Returns:
            The table.
        """
        if key not in parent:
            parent[key] = tomlkit.table(is_super_table=super_table)
        return parent[key]

    @staticmethod
    def _array(parent: _Table, key: str) -> items.Array:
        """Return an array of a tomlkit table, adding an empty one if missing.

        Args:
            parent: The table.
            key: The array's key.

        Returns:
            The array.
        """
        if key not in parent:
            parent[key] = tomlkit.array()
        return parent[key]
