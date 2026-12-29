"""Tests for `mothership.domain.models.member_template`."""

import pathlib

import pytest

from mothership.domain import enums
from mothership.domain.models import member_template

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(("variable", "used"), [("name", True), ("description", False)])
def test_uses_tells_which_variables_the_template_has(variable: str, used: bool) -> None:
    """A template uses exactly the variables found in its layers."""
    # GIVEN mothership's own template, using only `name`
    template = member_template.MemberTemplate((enums.TemplateKind.MEMBER,), frozenset({"name"}))

    # WHEN asking whether it uses a variable: `variable`
    answer = template.uses(variable)

    # THEN only the variables found count
    assert answer is used


@pytest.mark.parametrize(
    ("base", "own"),
    [(enums.TemplateKind.MEMBER, True), (pathlib.Path("/nostromo/templates/member"), False)],
    ids=["mothership", "project"],
)
def test_own_base_follows_the_first_layer(base: member_template.Layer, own: bool) -> None:
    """The base is mothership's own exactly when the first layer is the bundled member."""
    # GIVEN a template whose base is `base`, with mothership's image layer on top
    template = member_template.MemberTemplate((base, enums.TemplateKind.MEMBER_IMAGE), frozenset())

    # WHEN asking whether the base is mothership's own
    answer = template.own_base

    # THEN it follows the first layer
    assert answer is own
