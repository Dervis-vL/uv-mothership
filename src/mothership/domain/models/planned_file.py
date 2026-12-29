"""A file a plan will create, decided before anything touches the disk."""

import dataclasses
import pathlib


@dataclasses.dataclass(frozen=True, slots=True)
class PlannedFile:
    """A file to create, relative to the target directory.

    Attributes:
        path: Where the file goes, relative to the target directory.
        content: The file's text.
    """

    path: pathlib.PurePosixPath
    content: str = ""
