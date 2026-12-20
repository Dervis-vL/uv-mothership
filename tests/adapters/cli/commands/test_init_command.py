"""Tests for `mothership.adapters.cli.commands.init_command`, end to end through the CLI."""

import pathlib
import subprocess
import tomllib
from collections.abc import Callable

import pytest
from typer import testing

from mothership.adapters import cli
from mothership.application import results
from mothership.domain import constants

pytestmark = pytest.mark.unit

type MakeCli = Callable[..., cli.MothershipCli]


def _toml(root: pathlib.Path) -> dict:
    """Read the workspace's root pyproject.toml."""
    return tomllib.loads((root / "pyproject.toml").read_text())


def test_init_with_flags(
    runner: testing.CliRunner, make_cli: MakeCli, tmp_path: pathlib.Path
) -> None:
    """With every value as a flag, init writes the workspace, runs git and suggests a sync."""
    # GIVEN a target directory whose name needs normalising
    target = tmp_path / "Pizza_Map"
    flags = ["-y", "--no-sync", "-p", "3.13", "-g", "libs,services", "--coverage", "90"]

    # WHEN running init with every choice as a flag
    result = runner.invoke(make_cli().app, ["init", str(target), *flags])

    # THEN the workspace uses those choices and the output says what happened
    assert result.exit_code == 0, result.output
    toml = _toml(target)
    assert "project" not in toml
    assert (target / "README.md").read_text().startswith("# pizza-map\n")  # normalised dir name
    assert (target / ".python-version").read_text() == "3.13\n"
    assert toml["tool"]["uv"]["workspace"]["members"] == ["libs/*", "services/*"]
    assert toml["tool"]["coverage"]["report"]["fail_under"] == 90
    assert (target / ".git").is_dir()
    assert "✓ Created workspace 'pizza-map'" in result.output
    assert "Initialised a git repository" in result.output
    assert f"cd {target}\n" in result.output
    assert "  uv sync\n" in result.output


def test_init_never_wraps_long_paths(
    runner: testing.CliRunner, make_cli: MakeCli, tmp_path: pathlib.Path
) -> None:
    """A long target path stays on one line, so the `cd` hint can be copy-pasted."""
    # GIVEN a path longer than 80 columns, where Rich would hard-wrap the `cd <dir>` hint
    target = tmp_path / ("deep-space-" * 8 + "nostromo")

    # WHEN running init there
    result = runner.invoke(make_cli().app, ["init", str(target), "-y", "--no-sync", "--no-git"])

    # THEN the `cd` hint is printed on one line
    assert result.exit_code == 0, result.output
    assert f"cd {target}\n" in result.output


def test_init_defaults_in_current_dir(
    runner: testing.CliRunner,
    make_cli: MakeCli,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without a directory or flags, init uses the current directory and the defaults."""
    # GIVEN the current directory as the target
    workspace = tmp_path / "sulaco"
    workspace.mkdir()
    monkeypatch.chdir(workspace)

    # WHEN running init without a directory
    result = runner.invoke(make_cli().app, ["init", "-y", "--no-sync", "--no-git"])

    # THEN the workspace has the defaults, no git repository and no `cd` hint
    assert result.exit_code == 0, result.output
    assert (workspace / ".python-version").read_text() == f"{constants.PYTHON_OPTION.default}\n"
    assert _toml(workspace)["tool"]["uv"]["workspace"]["members"] == [
        f"{group}/*" for group in constants.GROUPS_OPTION.default
    ]
    assert not (workspace / ".git").exists()
    assert "cd " not in result.output


def test_init_interactive_reprompts_until_valid(
    runner: testing.CliRunner, make_cli: MakeCli, tmp_path: pathlib.Path
) -> None:
    """A bad prompt answer is explained and asked again; empty answers take the defaults."""
    # GIVEN answers with a bad name and an unsupported Python version in between
    answers = [
        "Bad Name!",  # rejected
        "sulaco",
        "2.7",  # rejected
        "",  # default python
        "data_products, jobs",
        "",  # default coverage
        "y",  # confirm
    ]

    # WHEN answering the prompts
    result = runner.invoke(
        make_cli().app,
        ["init", str(tmp_path / "sulaco"), "--no-sync"],
        input="\n".join(answers) + "\n",
    )

    # THEN each bad answer was explained and the good ones were used
    assert result.exit_code == 0, result.output
    assert "Launching a new mothership in" in result.output
    assert "not a valid project name" in result.output
    assert "Python 2.7 is not supported" in result.output
    toml = _toml(tmp_path / "sulaco")
    assert toml["tool"]["uv"]["workspace"]["members"] == ["data_products/*", "jobs/*"]
    assert toml["tool"]["coverage"]["report"]["fail_under"] == constants.COVERAGE_OPTION.default


def test_init_can_be_declined(
    runner: testing.CliRunner, make_cli: MakeCli, tmp_path: pathlib.Path
) -> None:
    """Declining the confirmation exits without creating anything."""
    # GIVEN every value as a flag, so only the confirmation is asked
    flags = ["-n", "x", "-p", "3.14", "-g", "libs", "--coverage", "80", "--no-sync"]

    # WHEN the user declines
    result = runner.invoke(make_cli().app, ["init", str(tmp_path / "x"), *flags], input="n\n")

    # THEN init stops and creates nothing
    assert result.exit_code == 1
    assert not (tmp_path / "x").exists()


def test_init_rejects_bad_flag(
    runner: testing.CliRunner, make_cli: MakeCli, tmp_path: pathlib.Path
) -> None:
    """A bad flag value fails at once with a usage error, naming what is supported."""
    # GIVEN an unsupported Python version as a flag
    flags = ["-y", "--python", "3.9"]

    # WHEN running init
    result = runner.invoke(make_cli().app, ["init", str(tmp_path), *flags])

    # THEN it stops with a usage error that explains why
    assert result.exit_code == 2
    assert "Python 3.9 is" in result.output


def test_init_rejects_an_unusable_directory_name_without_prompting(
    runner: testing.CliRunner, make_cli: MakeCli, tmp_path: pathlib.Path
) -> None:
    """With `--yes`, a directory name that cannot be a project name is a usage error."""
    # GIVEN a directory name that cannot become a project name
    target = tmp_path / "!!!"

    # WHEN running init there without prompting
    result = runner.invoke(make_cli().app, ["init", str(target), "-y", "--no-sync"])

    # THEN it stops with a usage error that explains why
    assert result.exit_code == 2
    assert "not a valid project name" in result.output


def test_init_never_overwrites(
    runner: testing.CliRunner, make_cli: MakeCli, tmp_path: pathlib.Path
) -> None:
    """An existing file stops init before anything is written, and stays untouched."""
    # GIVEN a README.md that is already there
    (tmp_path / "README.md").write_text("mine\n")

    # WHEN running init there
    result = runner.invoke(make_cli().app, ["init", str(tmp_path), "-y", "--no-sync"])

    # THEN it refuses, names the file and leaves it untouched
    assert result.exit_code == 1
    assert "✗ Refusing to overwrite existing files:\n  - README.md\n" in result.output
    assert (tmp_path / "README.md").read_text() == "mine\n"
    assert not (tmp_path / "pyproject.toml").exists()


def test_init_inside_existing_repo_skips_git_init(
    runner: testing.CliRunner, make_cli: MakeCli, tmp_path: pathlib.Path
) -> None:
    """Inside an existing repository, init neither runs `git init` nor mentions git."""
    # GIVEN a target inside an existing git repository
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    # WHEN running init in a new folder inside that repository
    result = runner.invoke(make_cli().app, ["init", str(tmp_path / "mono"), "-y", "--no-sync"])

    # THEN no second repository is made and git is not mentioned
    assert result.exit_code == 0, result.output
    assert not (tmp_path / "mono" / ".git").exists()
    assert "git" not in result.output.replace(".gitignore", "").replace(".gitkeep", "")


@pytest.mark.parametrize(
    ("answer", "messages"),
    [
        (None, ["git not found; skipping `git init`"]),
        (
            results.CommandResult(128, stderr="permission denied"),
            ["Could not run `git init`", "permission denied"],
        ),
    ],
)
def test_init_git_problems_are_warnings(
    runner: testing.CliRunner,
    make_cli: MakeCli,
    tmp_path: pathlib.Path,
    answer: results.CommandResult | None,
    messages: list[str],
) -> None:
    """A missing or failing git is a warning: init still succeeds."""
    # GIVEN git is missing (None) or fails: `answer`
    app = make_cli({"git rev-parse": answer, "git init": answer}).app

    # WHEN running init
    result = runner.invoke(app, ["init", str(tmp_path / "x"), "-y", "--no-sync"])

    # THEN init still succeeds and warns about git
    assert result.exit_code == 0
    for message in messages:
        assert message in result.output


@pytest.mark.parametrize(
    ("answer", "messages", "suggests_sync"),
    [
        (None, ["uv not found"], True),
        (results.CommandResult(1, stderr="no network"), ["`uv sync` failed", "no network"], True),
        (results.CommandResult(0), ["Synced the workspace"], False),
    ],
)
def test_init_sync_outcomes(  # noqa: PLR0913, PLR0917 - pytest fixtures and parameters
    runner: testing.CliRunner,
    make_cli: MakeCli,
    tmp_path: pathlib.Path,
    answer: results.CommandResult | None,
    messages: list[str],
    suggests_sync: bool,
) -> None:
    """Each `uv sync` outcome is reported, and `uv sync` is suggested unless it worked."""
    # GIVEN uv is missing (None), fails or succeeds: `answer`
    app = make_cli({"uv sync": answer}).app

    # WHEN running init with sync
    result = runner.invoke(app, ["init", str(tmp_path / "x"), "-y", "--no-git"])

    # THEN init still succeeds and reports how the sync went
    assert result.exit_code == 0
    for message in messages:
        assert message in result.output
    assert ("  uv sync\n" in result.output) is suggests_sync
