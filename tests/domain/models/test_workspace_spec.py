"""Tests for `mothership.domain.models.workspace_spec`."""

import pytest

from mothership.domain import constants
from mothership.domain.models import values, workspace_spec

pytestmark = pytest.mark.unit


def test_spec_defaults() -> None:
    """A spec built from a name alone takes every other choice from the defaults."""
    # GIVEN only a project name
    name = values.ProjectName("nostromo")

    # WHEN building the spec
    spec = workspace_spec.WorkspaceSpec(name=name)

    # THEN every other choice is its default
    assert spec.python == values.PythonVersion(constants.PYTHON_OPTION.default)
    assert spec.groups == values.MemberGroups(constants.GROUPS_OPTION.default)
    assert spec.coverage == values.CoverageThreshold(constants.COVERAGE_OPTION.default)


def test_template_context_holds_plain_values() -> None:
    """The template context holds strings, lists and numbers, not value objects."""
    # GIVEN a spec with a choice for everything
    spec = workspace_spec.WorkspaceSpec(
        name=values.ProjectName("nostromo"),
        python=values.PythonVersion("3.13"),
        groups=values.MemberGroups(("libs",)),
        coverage=values.CoverageThreshold(95),
    )

    # WHEN turning it into template data
    context = spec.template_context()

    # THEN the data holds plain text, lists and numbers
    assert context == {
        "name": "nostromo",
        "python": "3.13",
        "python_tag": "py313",
        "groups": ["libs"],
        "coverage": 95,
    }
