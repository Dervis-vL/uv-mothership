"""Errors mothership raises on purpose.

Every error derives from `MothershipError`, so a driving adapter such as the CLI can catch
one type, show its message and exit, while unexpected errors still surface as bugs.
"""

from collections.abc import Iterable
from pathlib import PurePosixPath


class MothershipError(Exception):
    """Base class for every error mothership raises on purpose."""


class InvalidValueError(MothershipError):
    """A value given by the user, e.g. a project name or Python version, is not usable."""


class FileConflictError(MothershipError):
    """Files that mothership would create already exist; it never overwrites them.

    Attributes:
        paths: The existing paths, relative to the target directory.
    """

    def __init__(self, paths: Iterable[PurePosixPath]) -> None:
        """Create the error.

        Args:
            paths: The existing paths, relative to the target directory.
        """
        self.paths = tuple(paths)
        listing = "\n".join(f"  - {path}" for path in self.paths)
        super().__init__(f"Refusing to overwrite existing files:\n{listing}")


class ToolNotFoundError(MothershipError):
    """An external tool such as git or uv is not installed.

    Attributes:
        tool: The executable that was not found.
    """

    def __init__(self, tool: str) -> None:
        """Create the error.

        Args:
            tool: The executable that was not found.
        """
        self.tool = tool
        super().__init__(f"{tool} not found")
