"""Tests for `mothership.domain.exceptions`."""

import pathlib

import pytest

from mothership.domain import exceptions

pytestmark = pytest.mark.unit


def test_file_conflict_error_lists_the_paths() -> None:
    """A file conflict lists every existing path and is a `MothershipError`."""
    # GIVEN two files that already exist
    paths = [pathlib.PurePosixPath("README.md"), pathlib.PurePosixPath("a/b")]

    # WHEN raising a conflict for them
    conflict = exceptions.FileConflictError(paths)

    # THEN the error lists both files
    assert isinstance(conflict, exceptions.MothershipError)
    assert conflict.paths == (pathlib.PurePosixPath("README.md"), pathlib.PurePosixPath("a/b"))
    assert str(conflict) == "Refusing to overwrite existing files:\n  - README.md\n  - a/b"


def test_tool_not_found_error_names_the_tool() -> None:
    """A missing tool is named in the error, which is a `MothershipError`."""
    # GIVEN a tool name
    tool = "uv"

    # WHEN raising that the tool is missing
    missing = exceptions.ToolNotFoundError(tool)

    # THEN the error names the tool
    assert isinstance(missing, exceptions.MothershipError)
    assert missing.tool == "uv"
    assert str(missing) == "uv not found"


def test_workspace_not_found_error_suggests_init() -> None:
    """Outside a workspace, the error names the directory and suggests `mother init`."""
    # GIVEN a directory that is not in a workspace
    start = pathlib.PurePath("/lv-426")

    # WHEN raising that no workspace was found
    missing = exceptions.WorkspaceNotFoundError(start)

    # THEN the error names the directory and the way out
    assert isinstance(missing, exceptions.MothershipError)
    assert missing.start == start
    assert str(missing).startswith("No uv workspace found in /lv-426 or its parents")
    assert "mother init" in str(missing)
