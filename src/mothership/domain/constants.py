"""Defaults and limits that define a new workspace."""

from typing import Final

from mothership.domain import enums, models

MAX_COVERAGE: Final[int] = 100
"""Highest possible coverage threshold in percent."""

GITKEEP: Final[str] = ".gitkeep"
"""Placeholder file that keeps an empty member directory in git."""


NAME_OPTION: Final[models.Option[str]] = models.Option(
    flag="--name",
    short="-n",
    label="Project name",
    help="Project name; defaults to the directory name.",
    default="",
)
"""The project name; the CLI replaces the empty default with the directory's name."""

PYTHON_OPTION: Final[models.Option[enums.SupportedPyVersions]] = models.Option(
    flag="--python",
    short="-p",
    label="Workspace Python version",
    help=f"Workspace Python version, e.g. {enums.SupportedPyVersions.PY314}.",
    default=enums.SupportedPyVersions.PY314,
)
"""The Python version the workspace targets; members default to it."""

GROUPS_OPTION: Final[models.Option[tuple[str, ...]]] = models.Option(
    flag="--groups",
    short="-g",
    label="Member directories (comma-separated)",
    help="Comma-separated member directories.",
    default=("apps", "libs", "services"),
)
"""The directories that hold the workspace members."""

COVERAGE_OPTION: Final[models.Option[int]] = models.Option(
    flag="--coverage",
    label="Coverage threshold (%)",
    help="Coverage threshold in percent.",
    default=80,
)
"""The coverage threshold for the whole workspace."""

ALL_OPTIONS: Final[tuple[models.Option[object], ...]] = (
    NAME_OPTION,
    PYTHON_OPTION,
    GROUPS_OPTION,
    COVERAGE_OPTION,
)
"""Every option, e.g. to check that no two share a short flag."""
