"""Port for reading and writing files."""

import pathlib
from typing import Protocol


class IFileSystem(Protocol):
    """Access to the files of the workspace being worked on."""

    def exists(self, path: pathlib.Path) -> bool:
        """Tell whether something already exists at a path.

        Args:
            path: The path to check.

        Returns:
            True if a file or directory exists there.
        """
        ...

    def write_text(self, path: pathlib.Path, content: str) -> None:
        """Write a text file, creating missing parent directories.

        Args:
            path: Where to write.
            content: The file's text.
        """
        ...
