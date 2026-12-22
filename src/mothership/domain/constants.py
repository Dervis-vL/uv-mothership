"""Defaults and limits that define a new workspace and its members."""

from typing import Final

from mothership.domain import enums
from mothership.domain.models import argument, option

MAX_COVERAGE: Final[int] = 100
"""Highest possible coverage threshold in percent."""

GITKEEP: Final[str] = ".gitkeep"
"""Placeholder file that keeps an empty member directory in git."""

PYPROJECT: Final[str] = "pyproject.toml"
"""The file that makes a directory a project, a member or a workspace root."""

PYTHON_VERSION: Final[str] = ".python-version"
"""The file with the workspace's Python version."""

MEMBER_VARIABLES: Final[frozenset[str]] = frozenset(
    {
        "name",
        "module",
        "group",
        "description",
        "python",
        "author_name",
        "author_email",
        "version",
        "build_backend",
        "changelog",
        "scope_file",
        "scope_variable",
        "tag_name",
        "deploy",
        "classifiers",
        "repository_url",
        "uv_version",
        "members",
    }
)
"""The variables a member template can use; documented in docs/use-cases/new.md (NEW-6)."""

NAME_OPTION: Final[option.Option[str]] = option.Option(
    flag="--name",
    short="-n",
    label="Project name",
    help="Project name; defaults to the directory name.",
    default="",
)
"""The project name; the CLI replaces the empty default with the directory's name."""

PYTHON_OPTION: Final[option.Option[enums.SupportedPyVersions]] = option.Option(
    flag="--python",
    short="-p",
    label="Workspace Python version",
    help=f"Workspace Python version, e.g. {enums.SupportedPyVersions.PY314}.",
    default=enums.SupportedPyVersions.PY314,
)
"""The Python version the workspace targets; members default to it."""

GROUPS_OPTION: Final[option.Option[tuple[str, ...]]] = option.Option(
    flag="--groups",
    short="-g",
    label="Member directories (comma-separated)",
    help="Comma-separated member directories.",
    default=("apps", "libs", "services"),
)
"""The directories that hold the workspace members."""

COVERAGE_OPTION: Final[option.Option[int]] = option.Option(
    flag="--coverage",
    label="Coverage threshold (%)",
    help="Coverage threshold in percent.",
    default=80,
)
"""The coverage threshold for the whole workspace."""

DESCRIPTION_OPTION: Final[option.Option[str]] = option.Option(
    flag="--description",
    short="-d",
    label="Description (one line, may be blank)",
    help="One-line description of the member; asked only if the template uses it.",
    default="",
)
"""The new member's description."""

DEPENDENTS_OPTION: Final[option.Option[tuple[str, ...]]] = option.Option(
    flag="--dependents",
    label="Members that depend on it (comma-separated, blank for none)",
    help="Comma-separated existing members that depend on the new member.",
    default=(),
)
"""Existing members that get the new member as a workspace dependency."""

DEPLOY_OPTION: Final[option.Option[tuple[str, ...]]] = option.Option(
    flag="--deploy",
    label="Deployed as (wheel, image, bundle; comma-separated, or none)",
    help=(
        "How the member is deployed: wheel, image and/or bundle, or none; defaults to "
        "its group's deploy in [tool.mothership.groups]."
    ),
    default=(),
)
"""How the new member is deployed; per call, the default is its group's."""

TEMPLATES_OPTION: Final[option.Option[str]] = option.Option(
    flag="--templates",
    short="-t",
    label="Member template layers directory",
    help=(
        "Directory with your member template layers (member/, member-image/, ...); "
        "defaults to `templates` in [tool.mothership.new]. Missing layers are mothership's."
    ),
    default="",
)
"""Where the project's member template layers are; empty means the configured ones."""

MEMBER_ARGUMENT: Final[argument.Argument] = argument.Argument(
    name="MEMBER",
    label="New member, as group/name (e.g. libs/data-utils)",
    help="The new member as group/name, e.g. libs/data-utils.",
)
"""The new member's group and name; prompted for when not given."""

ALL_OPTIONS: Final[tuple[option.Option[object], ...]] = (
    NAME_OPTION,
    PYTHON_OPTION,
    GROUPS_OPTION,
    COVERAGE_OPTION,
    DESCRIPTION_OPTION,
    DEPENDENTS_OPTION,
    DEPLOY_OPTION,
    TEMPLATES_OPTION,
)
"""Every option, e.g. to check that no two share a short flag."""
