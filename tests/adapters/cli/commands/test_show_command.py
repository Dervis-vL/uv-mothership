"""Tests for `mothership.adapters.cli.commands.show_command`, end to end through the CLI."""

import pathlib
import textwrap
from collections.abc import Callable

import pytest
from typer import testing

from mothership.adapters import cli

pytestmark = pytest.mark.unit

type MakeCli = Callable[..., cli.MothershipCli]

ROOT_TOML = """\
[tool.uv.workspace]
members = ["apps/*", "libs/*", "services/*"]
exclude = ["libs/legacy_*"]

[tool.mothership.groups]
apps = { deploy = ["image"] }
"""


def _write(path: pathlib.Path, text: str) -> None:
    """Write a file, creating its directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text), encoding="utf-8")


def _member(root: pathlib.Path, path: str, name: str, version: str | None, deploy: str) -> None:
    """Write a member's pyproject.toml; a version of None is dynamic."""
    version_line = 'dynamic = ["version"]' if version is None else f'version = "{version}"'
    _write(
        root / path / "pyproject.toml",
        f'[project]\nname = "{name}"\n{version_line}\n\n[tool.mothership]\ndeploy = {deploy}\n',
    )


@pytest.fixture
def nostromo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A workspace with images, a wheel, an empty group and an excluded project, as cwd."""
    root = tmp_path / "nostromo"
    _write(root / "pyproject.toml", ROOT_TOML)
    _write(root / ".python-version", "3.13\n")
    _member(root, "apps/web", "web", "1.2.0", '["image", "bundle"]')
    _member(root, "apps/scanner", "scanner", None, '["image"]')
    _member(root, "libs/data_utils", "data-utils", "0.3.0", '["wheel"]')
    _member(root, "libs/legacy_io", "legacy-io", "0.0.9", "[]")
    (root / "services").mkdir()
    monkeypatch.chdir(root / "apps" / "web")
    return root


@pytest.fixture
def show(runner: testing.CliRunner, make_cli: MakeCli) -> Callable[[], testing.Result]:
    """Run `mother show` in the current directory."""

    def invoke() -> testing.Result:
        return runner.invoke(make_cli().app, ["show"])

    return invoke


def test_show_lists_the_workspace(
    nostromo: pathlib.Path, show: Callable[[], testing.Result]
) -> None:
    """Show lists the groups with their members, the deployables and the excluded projects."""
    # GIVEN the nostromo workspace, with the current directory inside a member

    # WHEN showing the workspace
    result = show()

    # THEN every part is listed, in aligned columns
    assert result.exit_code == 0, result.output
    assert f"🛸 Workspace nostromo {nostromo.resolve()}\n" in result.output
    assert "Python 3.13 · 3 members · 1 excluded\n" in result.output
    assert (
        textwrap.dedent("""\
        Groups and members
          apps/* (new members: image)
            scanner     -      image          apps/scanner
            web         1.2.0  image, bundle  apps/web
          libs/*
            data-utils  0.3.0  wheel          libs/data_utils
          services/*
            no members yet

        Deployables
          wheel   data-utils
          image   scanner, web
          bundle  web

        Excluded (in a group, but not installed, locked or checked)
          legacy-io   0.0.9  none           libs/legacy_io  (exclude: libs/legacy_*)
        """)
        in result.output
    )


def test_show_a_workspace_without_deployables(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, show: Callable[[], testing.Result]
) -> None:
    """Without deployables or excluded projects, show says so instead of leaving a gap."""
    # GIVEN a workspace with one member that is not deployed
    _write(tmp_path / "pyproject.toml", '[tool.uv.workspace]\nmembers = ["libs/*"]\n')
    _member(tmp_path, "libs/core", "core", "0.1.0", "[]")
    monkeypatch.chdir(tmp_path)

    # WHEN showing the workspace
    result = show()

    # THEN the counts and empty sections read plainly
    assert result.exit_code == 0, result.output
    assert " · 1 member · 0 excluded\n" in result.output
    assert "Deployables\n  none: no member has a [tool.mothership] deploy kind\n" in result.output
    assert "Excluded (in a group, but not installed, locked or checked)\n  none\n" in (
        result.output
    )


def test_show_a_workspace_without_member_globs(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, show: Callable[[], testing.Result]
) -> None:
    """A workspace whose members list is empty says where members would be configured."""
    # GIVEN a workspace root with an empty members list
    _write(tmp_path / "pyproject.toml", "[tool.uv.workspace]\nmembers = []\n")
    monkeypatch.chdir(tmp_path)

    # WHEN showing the workspace
    result = show()

    # THEN it points at the members list
    assert result.exit_code == 0, result.output
    assert "Groups and members\n  none: [tool.uv.workspace] members is empty\n" in result.output


def test_show_outside_a_workspace(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, show: Callable[[], testing.Result]
) -> None:
    """Outside a workspace, show stops and suggests `mother init`."""
    # GIVEN a directory outside any workspace
    monkeypatch.chdir(tmp_path)

    # WHEN showing the workspace
    result = show()

    # THEN it stops and points at init
    assert result.exit_code == 1
    assert "No uv workspace found in" in result.output
    assert "mother init" in result.output
