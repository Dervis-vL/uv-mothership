"""Tests for `mothership.domain.models.values`."""

import pytest

from mothership.domain import enums, exceptions
from mothership.domain.models import values

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("nostromo", "nostromo"),
        ("Pizza_Map", "pizza-map"),
        ("  weyland yutani  ", "weyland-yutani"),
        ("hadleys.hope", "hadleys-hope"),
        ("a", "a"),
    ],
)
def test_project_name_is_normalised(raw: str, expected: str) -> None:
    """A name as typed is normalised to its PEP 503 form."""
    # GIVEN a name as typed: `raw`

    # WHEN parsing it
    name = values.ProjectName.parse(raw)

    # THEN it comes out in its normalised form
    assert name.value == expected
    assert str(name) == expected


@pytest.mark.parametrize("raw", ["", "---", "pizza!", "café"])
def test_bad_project_names_are_rejected(raw: str) -> None:
    """A name with nothing valid left after normalising is rejected, quoting the input."""
    # GIVEN an unusable name: `raw`

    # WHEN parsing it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.ProjectName.parse(raw)

    # THEN the error quotes what was typed
    assert f"'{raw}' is not a valid project name" in str(exc.value)


def test_project_name_cannot_be_built_unnormalised() -> None:
    """The constructor refuses a name that `parse` would have normalised."""
    # GIVEN a name with capitals and an underscore
    unnormalised = "Not_Normalised"

    # WHEN building it directly, skipping parse
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.ProjectName(unnormalised)

    # THEN it is refused
    assert "not a valid project name" in str(exc.value)


@pytest.mark.parametrize("raw", ["3.12", "3.14", " 3.15 ", "3.14.2"])
def test_supported_python(raw: str) -> None:
    """A supported version is accepted as `X.Y` or `X.Y.Z`, ignoring whitespace."""
    # GIVEN a version as typed: `raw`

    # WHEN parsing it
    version = values.PythonVersion.parse(raw)

    # THEN the version is kept as typed, without the whitespace
    assert version.value == raw.strip()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("3.14", enums.SupportedPyVersions.PY314), ("3.14.2", enums.SupportedPyVersions.PY314)],
)
def test_python_minor_drops_the_patch(raw: str, expected: enums.SupportedPyVersions) -> None:
    """The supported release line ignores the patch number."""
    # GIVEN a version with or without a patch number: `raw`
    version = values.PythonVersion(raw)

    # WHEN asking for its release line
    minor = version.minor

    # THEN it is the 3.14 line, patch or not
    assert minor is expected


def test_python_tag_ignores_the_patch() -> None:
    """The target tag comes from the release line, so a patch number never leaks in."""
    # GIVEN a version with a patch number
    version = values.PythonVersion("3.14.2")

    # WHEN asking for its target tag
    tag = version.tag

    # THEN the tag has no patch number
    assert tag == "py314"


@pytest.mark.parametrize("raw", ["3", "3.14.1.1", "py314"])
def test_malformed_python_is_rejected(raw: str) -> None:
    """A version that is not `X.Y` or `X.Y.Z` is rejected as malformed."""
    # GIVEN a malformed version: `raw`

    # WHEN parsing it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.PythonVersion.parse(raw)

    # THEN it is refused as not a version at all
    assert "not a Python version" in str(exc.value)


@pytest.mark.parametrize("raw", ["3.11", "3.16", "2.7"])
def test_unsupported_python_is_rejected(raw: str) -> None:
    """A well-formed version outside `SupportedPyVersions` is rejected, listing the options."""
    # GIVEN an unsupported version: `raw`

    # WHEN parsing it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.PythonVersion.parse(raw)

    # THEN the error lists the versions that are supported
    assert f"supported; use {enums.SupportedPyVersions.listing()}" in str(exc.value)


def test_groups_from_a_string() -> None:
    """Comma-separated groups are split, trimmed and stripped of trailing slashes."""
    # GIVEN groups with stray spaces and a trailing slash
    raw = "apps, libs/ ,services"

    # WHEN parsing them
    groups = values.GroupNames.parse(raw)

    # THEN they come out clean, in order
    assert groups.names == ("apps", "libs", "services")
    assert list(groups) == ["apps", "libs", "services"]
    assert str(groups) == "apps, libs, services"


def test_groups_from_an_iterable() -> None:
    """Groups can also be given as an iterable of names."""
    # GIVEN a list with one group
    raw = ["libs"]

    # WHEN parsing it
    groups = values.GroupNames.parse(raw)

    # THEN that group is kept
    assert groups.names == ("libs",)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (" , ", "at least one"),
        ("Apps", "not a valid directory"),
        ("data-products", "not a valid directory"),
        ("libs/core", "not a valid"),
        ("libs,libs", "unique"),
    ],
)
def test_bad_groups(raw: str, message: str) -> None:
    """Empty, non-snake_case, nested or repeated group names are rejected."""
    # GIVEN unusable member directories: `raw`

    # WHEN parsing them
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.GroupNames.parse(raw)

    # THEN the error says what is wrong
    assert message in str(exc.value)


@pytest.mark.parametrize(("raw", "expected"), [("100", 100), (0, 0)])
def test_coverage_bounds_are_accepted(raw: str | int, expected: int) -> None:
    """Both ends of the 0-100 range are valid thresholds."""
    # GIVEN a threshold at a bound: `raw`

    # WHEN parsing it
    coverage = values.CoverageThreshold.parse(raw)

    # THEN it is kept as a whole number
    assert coverage.percent == expected


def test_coverage_must_be_built_from_an_int() -> None:
    """The constructor refuses a threshold that was not parsed to an `int` first."""
    # GIVEN a threshold as text, bypassing `parse`
    raw = "80"

    # WHEN building it directly
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.CoverageThreshold(raw)  # ty: ignore[invalid-argument-type]

    # THEN it is refused because it is not an int
    assert "must be of type int" in str(exc.value)


def test_coverage_shows_as_a_number() -> None:
    """A threshold prints as its plain number."""
    # GIVEN a threshold of 80
    coverage = values.CoverageThreshold(80)

    # WHEN turning it into text
    shown = str(coverage)

    # THEN it shows as just the number
    assert shown == "80"


@pytest.mark.parametrize(
    ("raw", "message"), [(101, "between 0 and 100"), ("eighty", "whole number")]
)
def test_bad_coverage(raw: str | int, message: str) -> None:
    """A threshold out of range or not a whole number is rejected."""
    # GIVEN an unusable threshold: `raw`

    # WHEN parsing it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.CoverageThreshold.parse(raw)

    # THEN the error says what is wrong
    assert message in str(exc.value)


@pytest.mark.parametrize(
    ("raw", "group", "name"),
    [
        ("libs/data-utils", "libs", "data-utils"),
        (" libs/Data_Utils/ ", "libs", "data-utils"),
        ("apps / web", "apps", "web"),
    ],
)
def test_member_path_is_parsed(raw: str, group: str, name: str) -> None:
    """`group/name` is split, trimmed and the name normalised."""
    # GIVEN a member as typed: `raw`

    # WHEN parsing it
    path = values.MemberPath.parse(raw)

    # THEN the group and the normalised name come out
    assert path.group == group
    assert path.name == values.ProjectName(name)


def test_member_path_derives_module_and_directory() -> None:
    """The module uses underscores, and the directory is the group plus the module."""
    # GIVEN a member with a hyphenated name
    path = values.MemberPath("libs", values.ProjectName("data-utils"))

    # WHEN asking for its module, directory and text
    derived = (path.module, str(path.directory), str(path))

    # THEN the module uses underscores and the text keeps the distribution name
    assert derived == ("data_utils", "libs/data_utils", "libs/data-utils")


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("data-utils", "give the new member as group/name"),
        ("libs/data/utils", "give the new member as group/name"),
        ("", "give the new member as group/name"),
        ("Libs/x", "'Libs' is not a valid directory name"),
        ("libs/!!", "not a valid project name"),
        ("libs/3d-tools", "module '3d_tools' must be a Python identifier"),
        ("libs/class", "module 'class' must be a Python identifier"),
    ],
)
def test_bad_member_paths(raw: str, message: str) -> None:
    """A member that is not `group/name`, or cannot be a Python module, is rejected."""
    # GIVEN an unusable member: `raw`

    # WHEN parsing it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.MemberPath.parse(raw)

    # THEN the error says why
    assert message in str(exc.value)


@pytest.mark.parametrize(
    "raw", ["web, data_utils, ,web", ["web", "Data-Utils", " "]], ids=["string", "iterable"]
)
def test_project_names_are_parsed_many_once_each(raw: str | list[str]) -> None:
    """Names are normalised, blanks dropped and repeats kept once, in the order given."""
    # GIVEN names as typed: `raw`

    # WHEN parsing them
    names = values.ProjectName.parse_many(raw)

    # THEN each normalised name appears once
    assert names == (values.ProjectName("web"), values.ProjectName("data-utils"))


def test_project_names_parsed_many_reject_a_bad_name() -> None:
    """A name that cannot be a project name is rejected."""
    # GIVEN a list with an unusable name
    raw = "web, !!"

    # WHEN parsing it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        values.ProjectName.parse_many(raw)

    # THEN the error quotes it
    assert "'!!' is not a valid project name" in str(exc.value)


def test_author_email_is_optional() -> None:
    """An author can be known by name only."""
    # GIVEN only a name
    name = "Ellen Ripley"

    # WHEN building the author
    author = values.Author(name)

    # THEN the email is empty
    assert author.email == ""


@pytest.mark.parametrize(
    ("uv_version", "expected"),
    [
        ("0.13.15", "uv_build>=0.13.15,<0.14"),
        ("1.9.0", "uv_build>=1.9.0,<1.10"),
        (None, "uv_build"),
        ("0.13", "uv_build"),
    ],
)
def test_build_backend_follows_the_uv_minor(uv_version: str | None, expected: str) -> None:
    """`uv_build` is pinned to the installed uv's minor, or left unpinned if unknown."""
    # GIVEN an installed uv version: `uv_version`
    backend = values.BuildBackend(uv_version)

    # WHEN writing the requirement
    requirement = str(backend)

    # THEN it is pinned below the next minor
    assert requirement == expected


@pytest.mark.parametrize(
    ("remote", "expected"),
    [
        ("git@github.com:weyland/nostromo.git", "https://github.com/weyland/nostromo"),
        ("https://github.com/weyland/nostromo.git\n", "https://github.com/weyland/nostromo"),
        ("https://token@gitlab.com/weyland/nostromo/", "https://gitlab.com/weyland/nostromo"),
        ("ssh://git@codeberg.org/weyland/nostromo.git", "https://codeberg.org/weyland/nostromo"),
        ("https://org@dev.azure.com/org/p/_git/r", "https://dev.azure.com/org/p/_git/r"),
        ("git@ssh.dev.azure.com:v3/org/p/r", None),
        ("/srv/git/nostromo.git", None),
    ],
)
def test_repository_url_from_a_remote(remote: str, expected: str | None) -> None:
    """HTTPS and SSH remotes become a web address; others (and Azure SSH) give none."""
    # GIVEN a git remote: `remote`

    # WHEN turning it into a web address
    url = values.RepositoryUrl.from_remote(remote)

    # THEN it is the address, without credentials or .git, or there is none
    assert (None if url is None else str(url)) == expected
