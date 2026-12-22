"""Tests for `mothership.adapters.clients.git_client`, against the real git where cheap."""

import pathlib
import subprocess
from typing import NoReturn

import pytest

from mothership.adapters.clients import git_client, process_runner
from mothership.application import results
from mothership.domain import exceptions, models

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


class Answers(process_runner.ProcessRunner):
    """A runner whose `git config` answers come from a table; None means "not set"."""

    def __init__(self, config: dict[str, str | None]) -> None:
        """Choose the configured values, by key."""
        self.config = config

    def run(self, *args: str, cwd: pathlib.Path | None = None) -> results.CommandResult:  # noqa: ARG002
        """Answer `git config <key>` from the table, failing as git does for a missing key."""
        value = self.config[args[2]]
        return results.CommandResult(1) if value is None else results.CommandResult(0, f"{value}\n")


def test_author_comes_from_the_git_config(tmp_path: pathlib.Path) -> None:
    """The author is the configured `user.name` and `user.email`."""
    # GIVEN the isolated git configuration of the test run (Ellen Ripley)
    git = git_client.GitClient(process_runner.ProcessRunner())

    # WHEN asking for the author
    author = git.author(tmp_path)

    # THEN it is the configured identity
    assert author == models.Author("Ellen Ripley", "ripley@nostromo.test")


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        ({"user.name": "Dallas", "user.email": None}, models.Author("Dallas")),
        ({"user.name": None, "user.email": "dallas@nostromo.test"}, None),
    ],
    ids=["no-email", "no-name"],
)
def test_author_needs_a_name(
    tmp_path: pathlib.Path, config: dict[str, str | None], expected: models.Author | None
) -> None:
    """Without an email the author is known by name; without a name there is none."""
    # GIVEN a git configuration with a missing value: `config`
    git = git_client.GitClient(Answers(config))

    # WHEN asking for the author
    author = git.author(tmp_path)

    # THEN only a name makes an author
    assert author == expected


def test_without_git_there_is_no_author(tmp_path: pathlib.Path) -> None:
    """Without git, there is no author instead of an error."""
    # GIVEN a machine without git
    git = git_client.GitClient(NoTools())

    # WHEN asking for the author
    author = git.author(tmp_path)

    # THEN there is none
    assert author is None


def test_repository_url_from_origin(tmp_path: pathlib.Path) -> None:
    """The repository's web address comes from the `origin` remote."""
    # GIVEN a repository with an SSH origin
    git = git_client.GitClient(process_runner.ProcessRunner())
    git.init(tmp_path)
    subprocess.run(
        ["git", "remote", "add", "origin", "git@github.com:weyland/nostromo.git"],
        cwd=tmp_path,
        check=True,
    )

    # WHEN asking for the repository's web address
    url = git.repository_url(tmp_path)

    # THEN it is the HTTPS address
    assert url == models.RepositoryUrl("https://github.com/weyland/nostromo")


def test_repository_url_without_origin(tmp_path: pathlib.Path) -> None:
    """Without an `origin` remote, there is no web address."""
    # GIVEN a repository without remotes
    git = git_client.GitClient(process_runner.ProcessRunner())
    git.init(tmp_path)

    # WHEN asking for the repository's web address
    url = git.repository_url(tmp_path)

    # THEN there is none
    assert url is None
