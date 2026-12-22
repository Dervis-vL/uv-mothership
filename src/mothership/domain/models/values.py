"""Value objects for what a user chooses for a new workspace or member.

Each value object validates itself on construction, so an invalid instance cannot exist.
`parse` turns raw user input (a flag or a prompt answer) into a value object, normalising
it first where that is friendly, e.g. `"Pizza_Map"` becomes the project name `pizza-map`.
"""

import keyword
import pathlib
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import ClassVar, Self

from mothership.domain import constants, enums, exceptions


@dataclass(frozen=True, slots=True)
class ProjectName:
    """A PEP 503 normalised project name, e.g. `pizza-map`.

    Attributes:
        value: The normalised name.
    """

    value: str

    _PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?")
    _SEPARATORS: ClassVar[re.Pattern[str]] = re.compile(r"[-_.\s]+")

    def __post_init__(self) -> None:
        """Reject a name that is not normalised.

        Raises:
            InvalidValueError: If the name is not lowercase kebab-case.
        """
        if not self._PATTERN.fullmatch(self.value):
            raise self._invalid(self.value)

    @classmethod
    def parse(cls, raw: str) -> Self:
        """Normalise a directory or user-typed name, e.g. `"Pizza_Map"` -> `pizza-map`.

        Args:
            raw: The name as typed or as found on disk.

        Returns:
            The normalised project name.

        Raises:
            InvalidValueError: If something invalid remains after normalising.
        """
        normalised = cls._SEPARATORS.sub("-", raw.strip()).strip("-").lower()
        if not cls._PATTERN.fullmatch(normalised):
            raise cls._invalid(raw)
        return cls(normalised)

    @classmethod
    def parse_many(cls, raw: str | Iterable[str]) -> tuple[Self, ...]:
        """Parse a comma-separated string or an iterable of names.

        Args:
            raw: E.g. `"web, data_utils"`; empty items are ignored.

        Returns:
            The names, normalised (`data_utils` -> `data-utils`), each kept once, in the
            order given.

        Raises:
            InvalidValueError: If a name is not a valid project name.
        """
        items = raw.split(",") if isinstance(raw, str) else raw
        names = (cls.parse(item.strip()) for item in items if item.strip())
        return tuple(dict.fromkeys(names))

    @staticmethod
    def _invalid(shown: str) -> exceptions.InvalidValueError:
        """Build the error for an unusable project name.

        Args:
            shown: The name as the user defined.

        Returns:
            The error, for the caller to raise.
        """
        msg = (
            f"'{shown}' is not a valid project name: "
            "use letters, digits and hyphens, starting and ending with a letter or digit"
        )
        return exceptions.InvalidValueError(msg)

    def __str__(self) -> str:
        """Return the name itself."""
        return self.value


@dataclass(frozen=True, slots=True)
class PythonVersion:
    """A supported Python 3 version, as `major.minor` or `major.minor.patch`.

    Attributes:
        value: The version string, e.g. `3.14` or `3.14.2`.
    """

    value: str

    _PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"\d+\.\d+(?:\.\d+)?")

    def __post_init__(self) -> None:
        """Reject a malformed or unsupported version.

        Raises:
            InvalidValueError: If the version is not `X.Y` or `X.Y.Z`, or `X.Y` is not
                one of `SupportedPythonVersions`.
        """
        if not self._PATTERN.fullmatch(self.value):
            msg = f"'{self.value}' is not a Python version like '{constants.PYTHON_OPTION.default}'"
            raise exceptions.InvalidValueError(msg)
        try:
            _ = self.minor
        except ValueError:
            msg = f"Python {self.value} is not supported; use {enums.SupportedPyVersions.listing()}"
            raise exceptions.InvalidValueError(msg) from None

    @classmethod
    def parse(cls, raw: str) -> Self:
        """Parse a version as typed, ignoring surrounding whitespace.

        Args:
            raw: The version as typed, e.g. `" 3.14 "`.

        Returns:
            The Python version.

        Raises:
            InvalidValueError: If the version is malformed or end-of-life.
        """
        return cls(raw.strip())

    @property
    def minor(self) -> enums.SupportedPyVersions:
        """The supported `major.minor` line this version belongs to, e.g. `3.14.2` -> `3.14`."""
        return enums.SupportedPyVersions(".".join(self.value.split(".")[:2]))

    @property
    def tag(self) -> str:
        """Target tag used by ruff and friends, e.g. `3.14` -> `py314`."""
        return self.minor.tag


@dataclass(frozen=True, slots=True)
class GroupNames:
    """The directories that hold workspace members, e.g. `apps`, `libs`, `services`.

    Attributes:
        names: The directory names, in the order given.
    """

    names: tuple[str, ...]

    _PATTERN: ClassVar[re.Pattern[str]] = re.compile(r"[a-z][a-z0-9_]*")

    def __post_init__(self) -> None:
        """Reject an empty, malformed or repeated set of directories.

        Raises:
            InvalidValueError: If there are no names, a name is not a lowercase directory name,
                or appears twice.
        """
        if not self.names:
            msg = "give at least one member directory name, e.g. 'libs'"
            raise exceptions.InvalidValueError(msg)
        for name in self.names:
            self.check(name)
        if len(set(self.names)) != len(self.names):
            msg = f"member directories must be unique, got {', '.join(self.names)}"
            raise exceptions.InvalidValueError(msg)

    @classmethod
    def parse(cls, raw: str | Iterable[str]) -> Self:
        """Parse a comma-separated string or an iterable of names.

        Args:
            raw: E.g. ``"apps, libs/"`` or ``["apps/", "libs"]``. Whitespace, empty items
                and trailing slashes are ignored.

        Returns:
            The member groups.

        Raises:
            InvalidValueError: If the result is empty, malformed or repeats a name.
        """
        items = raw.split(",") if isinstance(raw, str) else raw
        return cls(tuple(item.strip().strip("/") for item in items if item.strip()))

    @classmethod
    def check(cls, name: str) -> None:
        """Check one group name: the rule every group directory follows.

        Args:
            name: E.g. `libs`.

        Raises:
            InvalidValueError: If it is not lowercase letters, digits and `_`, starting
                with a letter.
        """
        if not cls._PATTERN.fullmatch(name):
            msg = f"'{name}' is not a valid directory name: use lowercase letters, digits and _."
            raise exceptions.InvalidValueError(msg)

    def __iter__(self) -> Iterator[str]:
        """Iterate over the directory names."""
        return iter(self.names)

    def __str__(self) -> str:
        """Return the names as a comma-separated list."""
        return ", ".join(self.names)


@dataclass(frozen=True, slots=True)
class CoverageThreshold:
    """A test coverage threshold in whole percent, from 0 to 100.

    Attributes:
        percent: The threshold.
    """

    percent: int

    def __post_init__(self) -> None:
        """Reject a threshold outside 0-100.

        Raises:
            InvalidValueError: If the threshold is out of range.
        """
        if not isinstance(self.percent, int):
            msg = "the provided coverage threshold must be of type int."
            raise exceptions.InvalidValueError(msg)
        if not 0 <= self.percent <= constants.MAX_COVERAGE:
            msg = f"the coverage threshold must be between 0 and {constants.MAX_COVERAGE}"
            raise exceptions.InvalidValueError(msg)

    @classmethod
    def parse(cls, raw: str | int) -> Self:
        """Parse a threshold as typed.

        Args:
            raw: E.g. `"80"` or `80`.

        Returns:
            The coverage threshold.

        Raises:
            InvalidValueError: If the value is not a whole number from 0 to 100.
        """
        try:
            percent = int(raw)
        except ValueError:
            msg = f"'{raw}' is not a whole number"
            raise exceptions.InvalidValueError(msg) from None
        return cls(percent)

    def __str__(self) -> str:
        """Return the threshold as a number."""
        return str(self.percent)


@dataclass(frozen=True, slots=True)
class MemberPath:
    """Where a new member goes and what it is called, e.g. `libs/data-utils`.

    The member's directory is its module name (`libs/data_utils`) and its distribution
    name uses hyphens (`data-utils`).

    Attributes:
        group: The member directory it goes in, e.g. `libs`.
        name: The member's distribution name, e.g. `data-utils`.
    """

    group: str
    name: ProjectName

    _EXAMPLE: ClassVar[str] = "libs/data-utils"

    def __post_init__(self) -> None:
        """Reject a malformed group, or a name that cannot be a Python module.

        Raises:
            InvalidValueError: If the group is not a valid member directory, or the
                module name is not a Python identifier or is a keyword.
        """
        GroupNames.check(self.group)
        if not self.module.isidentifier() or keyword.iskeyword(self.module):
            msg = (
                f"'{self.name}' cannot be a member name: its module '{self.module}' must be a "
                "Python identifier (start with a letter, not a keyword)"
            )
            raise exceptions.InvalidValueError(msg)

    @classmethod
    def parse(cls, raw: str) -> Self:
        """Parse `group/name` as typed, e.g. `"libs/Data_Utils"` -> `libs/data-utils`.

        Args:
            raw: The member as typed.

        Returns:
            The member path, with the name normalised.

        Raises:
            InvalidValueError: If it is not `group/name`, or either part is invalid.
        """
        parts = [part.strip() for part in raw.strip().strip("/").split("/")]
        if len(parts) != 2:  # noqa: PLR2004 - exactly a group and a name
            msg = f"give the new member as group/name, e.g. {cls._EXAMPLE}"
            raise exceptions.InvalidValueError(msg)
        group, name = parts
        return cls(group, ProjectName.parse(name))

    @property
    def module(self) -> str:
        """The member's import name, e.g. `data_utils`."""
        return self.name.value.replace("-", "_")

    @property
    def directory(self) -> pathlib.PurePosixPath:
        """The member's directory relative to the workspace root, e.g. `libs/data_utils`."""
        return pathlib.PurePosixPath(self.group, self.module)

    def __str__(self) -> str:
        """Return the member as `group/name`."""
        return f"{self.group}/{self.name}"


@dataclass(frozen=True, slots=True)
class RepositoryUrl:
    """The web address of a git repository, e.g. `https://github.com/owner/repo`.

    Attributes:
        value: The `https://` address, without credentials or a `.git` suffix.
    """

    value: str

    _HTTPS: ClassVar[re.Pattern[str]] = re.compile(r"https://(?:[^@/]+@)?(?P<rest>[^@\s]+)")
    _SSH: ClassVar[re.Pattern[str]] = re.compile(
        r"(?:ssh://)?[\w.-]+@(?P<host>[\w.-]+)[:/](?P<path>[^:\s]+)"
    )
    _UNMAPPABLE: ClassVar[tuple[str, ...]] = ("ssh.dev.azure.com", "vs-ssh.visualstudio.com")
    """SSH hosts whose web address is not the SSH path, e.g. Azure DevOps."""

    @classmethod
    def from_remote(cls, remote: str) -> Self | None:
        """Turn a git remote URL into the repository's web address.

        Args:
            remote: E.g. `git@github.com:owner/repo.git` or `https://github.com/owner/repo`.

        Returns:
            The web address, or None if it cannot be worked out from the remote.
        """
        remote = remote.strip()
        https = cls._HTTPS.fullmatch(remote)
        ssh = cls._SSH.fullmatch(remote)
        if https is not None:
            rest = https.group("rest")
        elif ssh is not None and ssh.group("host") not in cls._UNMAPPABLE:
            rest = f"{ssh.group('host')}/{ssh.group('path')}"
        else:
            return None
        return cls("https://" + rest.removesuffix("/").removesuffix(".git"))

    def __str__(self) -> str:
        """Return the address."""
        return self.value


@dataclass(frozen=True, slots=True)
class Author:
    """Who writes a new member, as `[project].authors` lists them.

    Attributes:
        name: The author's name.
        email: The author's email address, or empty if unknown.
    """

    name: str
    email: str = ""


@dataclass(frozen=True, slots=True)
class BuildBackend:
    """The `uv_build` requirement for a new member, pinned to the installed uv's minor.

    uv recommends `uv_build>=X.Y.Z,<X.(Y+1)`, as `uv init` writes it.

    Attributes:
        uv_version: The installed uv version, e.g. `0.13.15`, or None if unknown.
    """

    uv_version: str | None = None

    _VERSION: ClassVar[re.Pattern[str]] = re.compile(r"(\d+)\.(\d+)\.\d+")

    def __str__(self) -> str:
        """Return the requirement, e.g. `uv_build>=0.13.15,<0.14`; unpinned if unknown."""
        match = self._VERSION.fullmatch(self.uv_version or "")
        if match is None:
            return "uv_build"
        major, minor = int(match.group(1)), int(match.group(2))
        return f"uv_build>={self.uv_version},<{major}.{minor + 1}"
