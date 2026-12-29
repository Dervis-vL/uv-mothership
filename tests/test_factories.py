"""Tests for `mothership.factories`."""

import pytest

from mothership import factories
from mothership.application.use_cases import init_workspace, new_member, show_workspace

pytestmark = pytest.mark.unit


def test_factory_wires_the_init_use_case() -> None:
    """The factory builds the init use case, pinned to the running mothership version."""
    # GIVEN the real factory
    factory = factories.UseCaseFactory()

    # WHEN asking it for the init use case
    use_case = factory.init_workspace()

    # THEN it builds one that knows mothership's version
    assert isinstance(use_case, init_workspace.InitWorkspaceUseCase)
    assert use_case._mothership_version


def test_factory_wires_the_new_use_case() -> None:
    """The factory builds the new member use case."""
    # GIVEN the real factory
    factory = factories.UseCaseFactory()

    # WHEN asking it for the new member use case
    use_case = factory.new_member()

    # THEN it builds one
    assert isinstance(use_case, new_member.NewMemberUseCase)


def test_factory_wires_the_show_use_case() -> None:
    """The factory builds the show workspace use case."""
    # GIVEN the real factory
    factory = factories.UseCaseFactory()

    # WHEN asking it for the show workspace use case
    use_case = factory.show_workspace()

    # THEN it builds one
    assert isinstance(use_case, show_workspace.ShowWorkspaceUseCase)
