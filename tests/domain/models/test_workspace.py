"""Tests for `mothership.domain.models.workspace`."""

import pathlib

import pytest

from mothership.domain import constants, enums, exceptions
from mothership.domain.models import values, workspace

pytestmark = pytest.mark.unit

WEB = workspace.Member(values.ProjectName("web"), pathlib.PurePosixPath("apps/web"))
DATA = workspace.Member(values.ProjectName("data-utils"), pathlib.PurePosixPath("libs/data_utils"))
NOSTROMO = workspace.Workspace(
    root=pathlib.Path("/nostromo"),
    patterns=("apps/*", "libs/*", "services/core"),
    exclude=("libs/legacy_*",),
    members=(WEB, DATA),
)


def _path(raw: str) -> pathlib.PurePosixPath:
    """Turn text into a relative path."""
    return pathlib.PurePosixPath(raw)


def test_defaults_are_what_init_writes() -> None:
    """A workspace without configuration uses the release config and Python `init` writes."""
    # GIVEN only a root
    root = pathlib.Path("/sulaco")

    # WHEN building the workspace
    bare = workspace.Workspace(root=root)

    # THEN it has init's defaults
    assert bare.python == str(constants.PYTHON_OPTION.default)
    assert bare.release.template_context() == {
        "scope_file": "release_scope.env",
        "scope_variable": "RELEASE",
        "changelog": "CHANGELOG.md",
        "tag_format": "{name}/v{version}",
    }


@pytest.mark.parametrize(
    ("raw", "covered"),
    [
        ("apps/web", True),
        ("services/core", True),
        ("services/other", False),
        ("tools/codegen", False),
        ("apps/web/nested", False),
        ("apps", False),
        ("libs/legacy_io", False),
    ],
)
def test_covers_follows_the_member_and_exclude_globs(raw: str, covered: bool) -> None:
    """A directory is covered when a members glob matches all of it and no exclude does."""
    # GIVEN a directory: `raw`

    # WHEN asking whether the workspace covers it
    answer = NOSTROMO.covers(_path(raw))

    # THEN only whole matches that are not excluded count
    assert answer is covered


def test_find_by_name() -> None:
    """A member is found by its normalised name; an unknown name finds nothing."""
    # GIVEN a workspace with two members

    # WHEN looking up a known and an unknown name
    found = (NOSTROMO.find(values.ProjectName("web")), NOSTROMO.find(values.ProjectName("x")))

    # THEN only the known one is found
    assert found == (WEB, None)


def test_a_new_member_passes_the_check() -> None:
    """A new name in a covered directory passes, and comes back as it went in."""
    # GIVEN a member that does not exist yet
    path = values.MemberPath.parse("libs/engine")

    # WHEN checking it
    checked = NOSTROMO.check_new_member(path)

    # THEN it passes unchanged
    assert checked == path


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("services/data_utils", "a member named 'data-utils' already exists, in libs/data_utils"),
        ("libs/legacy_io", "libs/legacy_io is excluded from the workspace"),
    ],
)
def test_a_taken_or_excluded_member_fails_the_check(raw: str, message: str) -> None:
    """A name that is taken anywhere, or an excluded directory, is refused."""
    # GIVEN a member that cannot be added: `raw`
    path = values.MemberPath.parse(raw)

    # WHEN checking it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        NOSTROMO.check_new_member(path)

    # THEN the error says why
    assert message in str(exc.value)


def test_dependents_are_looked_up_in_order() -> None:
    """Dependents come back as members, in the order given."""
    # GIVEN the names of both members, in reverse order
    names = values.ProjectName.parse_many("data_utils, web")

    # WHEN looking them up
    found = NOSTROMO.dependents(names)

    # THEN both members come back in that order
    assert found == (DATA, WEB)


@pytest.mark.parametrize(
    ("ship", "listing"),
    [
        (NOSTROMO, "members: web, data-utils"),
        (workspace.Workspace(root=pathlib.Path("/")), "none yet"),
    ],
)
def test_an_unknown_dependent_lists_the_members(ship: workspace.Workspace, listing: str) -> None:
    """An unknown name is refused, listing the members there are."""
    # GIVEN a name that is not a member
    names = values.ProjectName.parse_many("bishop")

    # WHEN looking it up
    with pytest.raises(exceptions.InvalidValueError) as exc:
        ship.dependents(names)

    # THEN the error names it and lists the members
    assert "'bishop' is not a member of this workspace" in str(exc.value)
    assert listing in str(exc.value)


@pytest.mark.parametrize(
    ("tag_format", "expected"),
    [
        ("{name}/v{version}", "data-utils/v{new_version}"),
        ("release-{version}", "release-{new_version}"),
    ],
)
def test_tag_name_uses_bump_my_version_syntax(tag_format: str, expected: str) -> None:
    """The tag format gets the member's name, and `{version}` becomes `{new_version}`."""
    # GIVEN a tag format: `tag_format`
    release = workspace.ReleaseConfig(tag_format=tag_format)

    # WHEN building a member's tag name
    tag = release.tag_name(values.ProjectName("data-utils"))

    # THEN it is in bump-my-version's syntax
    assert tag == expected


def test_default_deploy_per_group() -> None:
    """A group's default deploy comes from the config; other groups deploy nothing."""
    # GIVEN apps deployed as images by default
    ship = workspace.Workspace(
        root=pathlib.Path("/sulaco"), groups=(workspace.Group("apps", enums.DeployKind.IMAGE),)
    )

    # WHEN asking for the defaults of apps and libs
    defaults = (str(ship.default_deploy("apps")), str(ship.default_deploy("libs")))

    # THEN apps are images and libs are not deployed
    assert defaults == ("image", "none")


def test_a_group_name_must_be_a_group_directory() -> None:
    """A group's name follows the same rule as the group directories init creates."""
    # GIVEN a name with a capital letter
    name = "Apps"

    # WHEN making a group with it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        workspace.Group(name)

    # THEN the error says why
    assert "'Apps' is not a valid directory name" in str(exc.value)
