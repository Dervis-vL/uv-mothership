"""Value objects for what a user chooses for a new workspace.

Each value object validates itself on construction, so an invalid instance cannot exist.
`parse` turns raw user input (a flag or a prompt answer) into a value object, normalising
it first where that is friendly, e.g. `"Pizza_Map"` becomes the project name `pizza-map`.
"""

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
class MemberGroups:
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
            if not self._PATTERN.fullmatch(name):
                msg = (
                    f"'{name}' is not a valid directory name: use lowercase letters, digits and _."
                )
                raise exceptions.InvalidValueError(msg)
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
