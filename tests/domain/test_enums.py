"""Tests for `mothership.domain.enums`."""

import pytest

from mothership.domain import enums, exceptions

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("version", list(enums.SupportedPyVersions))
def test_member_names_are_target_tags(version: enums.SupportedPyVersions) -> None:
    """Every supported version's member name is its target tag, e.g. `PY314` -> `py314`."""
    # GIVEN a supported version: `version`
    expected = "py" + version.value.replace(".", "")

    # WHEN asking for its tag
    tag = version.tag

    # THEN the tag is "py" plus the version without the dot
    assert tag == expected


def test_listing_names_every_supported_version_in_order() -> None:
    """The listing reads as a sentence, oldest version first."""
    # GIVEN the supported versions
    versions = enums.SupportedPyVersions

    # WHEN listing them
    listing = versions.listing()

    # THEN they read as a sentence, oldest first
    assert listing == "3.12, 3.13, 3.14 or 3.15"


@pytest.mark.parametrize(
    ("name", "expected"),
    [("member-image", enums.TemplateKind.MEMBER_IMAGE), ("member-wheel", None)],
)
def test_template_kind_by_directory_name(name: str, expected: enums.TemplateKind | None) -> None:
    """A bundled template tree is found by its directory name; unknown names find none."""
    # GIVEN a directory name: `name`

    # WHEN looking up the bundled template tree
    found = enums.TemplateKind.named(name)

    # THEN only bundled trees are found
    assert found is expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("wheel, Image, wheel", enums.DeployKind.WHEEL | enums.DeployKind.IMAGE),
        ("image,wheel", enums.DeployKind.WHEEL | enums.DeployKind.IMAGE),
        (["bundle"], enums.DeployKind.BUNDLE),
        ("none", enums.DeployKind.NONE),
        (" ", enums.DeployKind.NONE),
    ],
)
def test_deploy_kinds_are_parsed(raw: str | list[str], expected: enums.DeployKind) -> None:
    """Kinds are parsed case-insensitively, in any order; `none` or blank means none."""
    # GIVEN deploy kinds as typed: `raw`

    # WHEN parsing them
    deploy = enums.DeployKind.parse(raw)

    # THEN they combine into the expected kinds
    assert deploy == expected


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("lambda", "'lambda' is not a deploy kind: use wheel, image, bundle, or none"),
        ("none, image", "'none' cannot be combined with other deploy kinds"),
    ],
)
def test_bad_deploy_kinds(raw: str, message: str) -> None:
    """An unknown kind, or none with others, is rejected."""
    # GIVEN unusable deploy kinds: `raw`

    # WHEN parsing them
    with pytest.raises(exceptions.InvalidValueError) as exc:
        enums.DeployKind.parse(raw)

    # THEN the error says why
    assert str(exc.value) == message


@pytest.mark.parametrize(
    ("deploy", "expected"),
    [
        (enums.DeployKind.BUNDLE | enums.DeployKind.WHEEL, "wheel, bundle"),
        (enums.DeployKind.IMAGE, "image"),
        (enums.DeployKind.NONE, "none"),
    ],
)
def test_deploy_kinds_read_as_text(deploy: enums.DeployKind, expected: str) -> None:
    """Kinds read as a comma-separated list in declaration order, or `none`."""
    # GIVEN deploy kinds: `deploy`

    # WHEN showing them
    text = str(deploy)

    # THEN they read as expected
    assert text == expected


@pytest.mark.parametrize(
    ("deploy", "labels"),
    [
        (enums.DeployKind.IMAGE | enums.DeployKind.WHEEL, ["wheel", "image"]),
        (enums.DeployKind.NONE, []),
    ],
)
def test_deploy_kinds_labels(deploy: enums.DeployKind, labels: list[str]) -> None:
    """Each single kind has the label written in TOML; none has no labels."""
    # GIVEN deploy kinds: `deploy`

    # WHEN listing their labels
    found = deploy.labels

    # THEN there is one per single kind, in declaration order
    assert found == labels


def test_deploy_kinds_layers_are_named_after_them() -> None:
    """Each single kind's template layer is `member-<kind>`."""
    # GIVEN a wheel that is also an image
    deploy = enums.DeployKind.WHEEL | enums.DeployKind.IMAGE

    # WHEN asking for its layers
    layers = deploy.layers

    # THEN there is one per kind
    assert layers == ["member-wheel", "member-image"]
