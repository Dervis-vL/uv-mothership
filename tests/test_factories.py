"""Tests for `mothership.factories`."""

import pytest

from mothership import factories
from mothership.application.use_cases import init_workspace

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
