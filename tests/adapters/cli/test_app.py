"""Tests for `mothership.adapters.cli.app`: the top-level command line."""

from collections.abc import Callable

import pytest
from typer import testing

import mothership
from mothership.adapters import cli

pytestmark = pytest.mark.unit


def test_version(runner: testing.CliRunner, make_cli: Callable[..., cli.MothershipCli]) -> None:
    """`--version` prints the installed version and exits cleanly."""
    # GIVEN the CLI
    app = make_cli().app

    # WHEN asking for its version
    result = runner.invoke(app, ["--version"])

    # THEN it prints the installed version
    assert result.exit_code == 0
    assert result.output.strip() == f"uv-mothership {mothership.__version__}"


def test_no_args_shows_help(
    runner: testing.CliRunner, make_cli: Callable[..., cli.MothershipCli]
) -> None:
    """Without arguments, the help lists the commands."""
    # GIVEN the CLI
    app = make_cli().app

    # WHEN running it without arguments
    result = runner.invoke(app, [])

    # THEN the help lists the commands
    assert "init" in result.output
    assert "new" in result.output


def test_help_keeps_square_brackets(
    runner: testing.CliRunner, make_cli: Callable[..., cli.MothershipCli]
) -> None:
    """Help text shows TOML table names in square brackets instead of eating them as markup."""
    # GIVEN the CLI, whose new options name [tool.mothership] tables in their help
    app = make_cli().app

    # WHEN asking for the help of new
    result = runner.invoke(app, ["new", "--help"])

    # THEN the table names are printed as written
    assert "[tool.mothership.groups]" in result.output
    assert "[tool.mothership.new]" in result.output


def test_main_entry_point(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The `mother` entry point runs the real CLI."""
    # GIVEN a command line that asks for the version
    monkeypatch.setattr("sys.argv", ["mother", "--version"])

    # WHEN starting the CLI through its entry point
    with pytest.raises(SystemExit) as exc:
        cli.main()

    # THEN it exits cleanly after printing the version
    assert exc.value.code == 0
    assert mothership.__version__ in capsys.readouterr().out
