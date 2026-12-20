"""Tests for `mothership.adapters.storage.local_file_system`, on a temporary directory."""

import pathlib

import pytest

from mothership.adapters.storage import local_file_system

pytestmark = pytest.mark.unit


def test_write_creates_parents_and_exists_sees_it(tmp_path: pathlib.Path) -> None:
    """Writing creates missing parent directories, and `exists` sees the new file."""
    # GIVEN a path whose parent directories do not exist yet
    file_system = local_file_system.LocalFileSystem()
    target = tmp_path / "deck" / "c" / "log.txt"
    assert not file_system.exists(target)

    # WHEN writing a file there
    file_system.write_text(target, "Final report of the commercial starship Nostromo ✓\n")

    # THEN the folders were made and the file exists with its text
    assert file_system.exists(target)
    assert target.read_text(encoding="utf-8").endswith("✓\n")
