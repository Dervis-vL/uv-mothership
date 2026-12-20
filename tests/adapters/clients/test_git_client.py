"""Tests for `mothership.adapters.clients.git_client`, against the real git where cheap."""

import pathlib
import subprocess
from typing import NoReturn

import pytest

from mothership.adapters.clients import git_client, process_runner
from mothership.domain import exceptions

pytestmark = pytest.mark.unit


class NoTools(process_runner.ProcessRunner):
    """A runner on a machine without any tools installed."""

    def run(self, *args: str, cwd: pathlib.Path | None = None) -> NoReturn:  # noqa: ARG002
        """Raise as if the executable were not on the PATH."""
        raise exceptions.ToolNotFoundError(args[0])


def test_init_and_detection(tmp_path: pathlib.Path) -> None:
    """`init` creates a repository on `main`, which `is_repository` then recognises."""
    # GIVEN a directory that is not a repository
    git = git_client.GitClient(process_runner.ProcessRunner())
    assert git.is_repository(tmp_path) is False

    # WHEN running git init there
    result = git.init(tmp_path)

    # THEN it is now a repository on branch main
    assert result.ok
    assert git.is_repository(tmp_path) is True
    branch = subprocess.run(
        ["git", "symbolic-ref", "--short", "HEAD"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert branch.stdout.strip() == "main"


def test_without_git_no_directory_is_a_repository(tmp_path: pathlib.Path) -> None:
    """Without git, every directory counts as "not a repository" instead of failing."""
    # GIVEN a machine without git
    git = git_client.GitClient(NoTools())

    # WHEN asking if a directory is a repository
    is_repository = git.is_repository(tmp_path)

    # THEN the answer is no
    assert is_repository is False


def test_without_git_init_raises(tmp_path: pathlib.Path) -> None:
    """Without git, `init` raises so the use case can report the missing tool."""
    # GIVEN a machine without git
    git = git_client.GitClient(NoTools())

    # WHEN running git init
    with pytest.raises(exceptions.ToolNotFoundError) as exc:
        git.init(tmp_path)

    # THEN the error says git is missing
    assert exc.value.tool == "git"
