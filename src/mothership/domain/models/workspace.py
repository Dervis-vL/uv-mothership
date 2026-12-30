"""An existing uv workspace: its members and the configuration mothership reads."""

import dataclasses
import fnmatch
import pathlib
from collections.abc import Iterable

from mothership.domain import constants, enums, exceptions
from mothership.domain.models import values


@dataclasses.dataclass(frozen=True, slots=True)
class Member:
    """A workspace member: a directory with a `pyproject.toml` that has a `[project]`.

    Attributes:
        name: Its normalised distribution name, e.g. `data-utils`.
        path: Its directory relative to the workspace root, e.g. `libs/data_utils`.
        deploy: How it is deployed: `[tool.mothership] deploy` in its pyproject.toml.
        version: Its `[project].version`, or None if it is dynamic or missing.
    """

    name: values.ProjectName
    path: pathlib.PurePosixPath
    deploy: enums.DeployKind = enums.DeployKind.NONE
    version: str | None = None


@dataclasses.dataclass(frozen=True, slots=True)
class Group:
    """A member group's settings: `<name> = { ... }` in `[tool.mothership.groups]`.

    Attributes:
        name: The group directory, e.g. `apps`.
        deploy: How its new members are deployed unless the user says otherwise.
    """

    name: str
    deploy: enums.DeployKind = enums.DeployKind.NONE

    def __post_init__(self) -> None:
        """Reject a name that cannot be a group directory.

        Raises:
            InvalidValueError: If the name breaks the group name rule.
        """
        values.GroupNames.check(self.name)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class ReleaseConfig:
    """`[tool.mothership.release]`: how members are versioned and released.

    The defaults are what `mother init` writes.

    Attributes:
        scope_file: Each member's file that says how its next release bumps.
        scope_variable: The variable in that file, e.g. `RELEASE=minor`.
        changelog: Each member's changelog, with an `[Unreleased]` section.
        tag_format: The git tag of a member release, with `{name}` and `{version}`.
    """

    scope_file: str = "release_scope.env"
    scope_variable: str = "RELEASE"
    changelog: str = "CHANGELOG.md"
    tag_format: str = "{name}/v{version}"

    def template_context(self) -> dict[str, str]:
        """Plain values for the templates.

        Returns:
            Template variables: `scope_file`, `scope_variable`, `changelog`, `tag_format`.
        """
        return {
            "scope_file": self.scope_file,
            "scope_variable": self.scope_variable,
            "changelog": self.changelog,
            "tag_format": self.tag_format,
        }

    def tag_name(self, name: values.ProjectName) -> str:
        """Return a member's tag in bump-my-version's syntax, e.g. `data-utils/v{new_version}`.

        Args:
            name: The member's distribution name.

        Returns:
            The tag format with `{name}` filled in and `{version}` as `{new_version}`.
        """
        return self.tag_format.replace("{name}", name.value).replace("{version}", "{new_version}")


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Workspace:
    """A uv workspace as it is on disk.

    Attributes:
        root: The directory of the root `pyproject.toml`.
        patterns: `[tool.uv.workspace].members`: globs of member directories.
        exclude: `[tool.uv.workspace].exclude`: globs of directories that are not members.
        members: The members found on disk, sorted by path.
        excluded: Projects a `members` glob matches but an `exclude` glob takes out of
            the workspace, sorted by path: on disk, but not installed, locked or checked.
        python: The workspace Python from `.python-version`, e.g. `3.14`; without one,
            the default `init` writes.
        release: `[tool.mothership.release]`.
        groups: `[tool.mothership.groups]`: the groups that have settings.
        templates: `[tool.mothership.new].templates`: the project's directory of member
            template layers, relative to the root, if any.
    """

    root: pathlib.Path
    patterns: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    members: tuple[Member, ...] = ()
    excluded: tuple[Member, ...] = ()
    python: str = dataclasses.field(default_factory=lambda: str(constants.PYTHON_OPTION.default))
    release: ReleaseConfig = dataclasses.field(default_factory=ReleaseConfig)
    groups: tuple[Group, ...] = ()
    templates: pathlib.PurePosixPath | None = None

    def default_deploy(self, group: str) -> enums.DeployKind:
        """Return how a new member of a group is deployed unless the user says otherwise.

        Args:
            group: The group directory, e.g. `apps`.

        Returns:
            The group's default from `[tool.mothership.groups]`, or none.
        """
        return next(
            (each.deploy for each in self.groups if each.name == group), enums.DeployKind.NONE
        )

    def covers(self, path: pathlib.PurePosixPath) -> bool:
        """Tell whether a directory is a member location: matched, and not excluded.

        Args:
            path: A directory relative to the root.

        Returns:
            True if a `members` glob matches it and no `exclude` glob does.
        """
        return self._first_match(path, self.patterns) is not None and not self.excludes(path)

    def excludes(self, path: pathlib.PurePosixPath) -> bool:
        """Tell whether an `exclude` glob matches a directory.

        Args:
            path: A directory relative to the root.

        Returns:
            True if the directory is excluded from the workspace.
        """
        return self.exclusion(path) is not None

    def exclusion(self, path: pathlib.PurePosixPath) -> str | None:
        """Return the `exclude` glob that takes a directory out of the workspace.

        Args:
            path: A directory relative to the root.

        Returns:
            The first `exclude` glob that matches it, or None if none does.
        """
        return self._first_match(path, self.exclude)

    def by_pattern(self) -> dict[str, tuple[Member, ...]]:
        """Group the members under the `members` glob that finds them.

        Returns:
            Every glob in order, with its members sorted by path; a member that several
            globs match is under the first. A glob without members maps to `()`.
        """
        first = {member: self._first_match(member.path, self.patterns) for member in self.members}
        return {
            pattern: tuple(member for member in self.members if first[member] == pattern)
            for pattern in self.patterns
        }

    def deployables(self) -> dict[enums.DeployKind, tuple[Member, ...]]:
        """Return the members that ship, per deploy kind.

        Returns:
            Each kind that at least one member has (wheel, image, bundle, in that order),
            with those members sorted by path. A member with several kinds is under each.
        """
        found = {
            kind: tuple(member for member in self.members if kind in member.deploy)
            for kind in enums.DeployKind
        }
        return {kind: members for kind, members in found.items() if members}

    def find(self, name: values.ProjectName) -> Member | None:
        """Return the member with a name.

        Args:
            name: The normalised distribution name.

        Returns:
            The member, or None if there is none by that name.
        """
        return next((member for member in self.members if member.name == name), None)

    def check_new_member(self, path: values.MemberPath) -> values.MemberPath:
        """Check that a new member can be added here.

        Args:
            path: The new member.

        Returns:
            The same member path, so this can serve as a parser.

        Raises:
            InvalidValueError: If a member by that name exists, or the directory is
                excluded from the workspace.
        """
        existing = self.find(path.name)
        if existing is not None:
            msg = f"a member named '{path.name}' already exists, in {existing.path}"
            raise exceptions.InvalidValueError(msg)
        if self.excludes(path.directory):
            msg = f"{path.directory} is excluded from the workspace by [tool.uv.workspace].exclude"
            raise exceptions.InvalidValueError(msg)
        return path

    def dependents(self, names: Iterable[values.ProjectName]) -> tuple[Member, ...]:
        """Look up the members that will depend on a new member.

        Args:
            names: Their names.

        Returns:
            The members, in the order given.

        Raises:
            InvalidValueError: If a name is not a member, listing the members there are.
        """
        found = []
        for name in names:
            member = self.find(name)
            if member is None:
                known = ", ".join(str(member.name) for member in self.members) or "none yet"
                msg = f"'{name}' is not a member of this workspace (members: {known})"
                raise exceptions.InvalidValueError(msg)
            found.append(member)
        return tuple(found)

    @staticmethod
    def _first_match(path: pathlib.PurePosixPath, patterns: Iterable[str]) -> str | None:
        """Return the first of some globs that matches a relative path, part by part.

        `*`, `?` and `[...]` match within one path part, as in uv; `**` is not supported.

        Args:
            path: A path relative to the root.
            patterns: Globs relative to the root, e.g. `libs/*`.

        Returns:
            The first glob that matches the whole path, or None if none does.
        """
        for pattern in patterns:
            parts = pathlib.PurePosixPath(pattern).parts
            if len(parts) == len(path.parts) and all(
                fnmatch.fnmatchcase(part, glob)
                for part, glob in zip(path.parts, parts, strict=True)
            ):
                return pattern
        return None
