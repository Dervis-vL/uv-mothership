"""The local disk, behind the `IFileSystem` port."""

import pathlib


class LocalFileSystem:
    """Implements `IFileSystem` on the local disk, writing UTF-8 text."""

    def exists(self, path: pathlib.Path) -> bool:
        """Tell whether something already exists at a path.

        Args:
            path: The path to check.

        Returns:
            True if a file or directory exists there.
        """
        return path.exists()

    def write_text(self, path: pathlib.Path, content: str) -> None:
        """Write a UTF-8 text file, creating missing parent directories.

        Args:
            path: Where to write.
            content: The file's text.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
