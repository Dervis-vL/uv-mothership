"""Tests for `mothership.domain.models.planned_file`."""

import pathlib

import pytest

from mothership.domain.models import planned_file

pytestmark = pytest.mark.unit


def test_a_planned_file_is_empty_by_default() -> None:
    """A file planned without content is created empty, like a `.gitkeep`."""
    # GIVEN a path and no content
    path = pathlib.PurePosixPath("libs/.gitkeep")

    # WHEN planning the file
    planned = planned_file.PlannedFile(path)

    # THEN its content is empty
    assert planned.content == ""
