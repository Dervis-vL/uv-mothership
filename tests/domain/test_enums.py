"""Tests for `mothership.domain.enums`."""

import pytest

from mothership.domain import enums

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
