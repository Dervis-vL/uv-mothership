"""Tests for `mothership.adapters.cli.commands.new_command`, end to end through the CLI."""

import pathlib
import tomllib
from collections.abc import Callable

import pytest
from typer import testing

from mothership.adapters import cli
from mothership.application import results

pytestmark = pytest.mark.unit

type MakeCli = Callable[..., cli.MothershipCli]


@pytest.fixture
def nostromo(
    runner: testing.CliRunner,
    make_cli: MakeCli,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> pathlib.Path:
    """A workspace made by `mother init`, as the current directory."""
    root = tmp_path / "nostromo"
    result = runner.invoke(make_cli().app, ["init", str(root), "-y", "--no-git", "--no-sync"])
    assert result.exit_code == 0, result.output
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def new(runner: testing.CliRunner, make_cli: MakeCli) -> Callable[..., testing.Result]:
    """Run `mother new` with arguments and typed input; uv sync is stubbed to succeed."""

    def invoke(*args: str, input: str | None = None) -> testing.Result:  # noqa: A002 - CliRunner's name
        app = make_cli({"uv sync": results.CommandResult(0)}).app
        return runner.invoke(app, ["new", *args], input=input)

    return invoke


def _toml(path: pathlib.Path) -> dict:
    """Read a pyproject.toml."""
    return tomllib.loads((path / "pyproject.toml").read_text())


def test_new_with_flags(nostromo: pathlib.Path, new: Callable[..., testing.Result]) -> None:
    """With flags, new writes the member, wires its dependents and lists every change."""
    # GIVEN a workspace with an app called web
    assert new("apps/web", "-y", "--no-sync").exit_code == 0

    # WHEN adding a library that web depends on
    result = new("libs/Data_Utils", "-d", "Shared data helpers", "--dependents", "web", "-y")

    # THEN the member exists, web depends on it, and the output lists the changes
    assert result.exit_code == 0, result.output
    member = _toml(nostromo / "libs" / "data_utils")
    assert member["project"]["name"] == "data-utils"
    assert member["project"]["description"] == "Shared data helpers"
    assert member["project"]["authors"] == [
        {"name": "Ellen Ripley", "email": "ripley@nostromo.test"}
    ]
    web = _toml(nostromo / "apps" / "web")
    assert web["project"]["dependencies"] == ["data-utils"]
    assert web["tool"]["uv"]["sources"] == {"data-utils": {"workspace": True}}
    assert "✓ Added member 'data-utils' in libs/data_utils (deploy: none)\n" in result.output
    assert "  + libs/data_utils/src/data_utils/__init__.py\n" in result.output
    assert "  ~ apps/web/pyproject.toml (depends on data-utils)\n" in result.output
    assert "✓ Synced the workspace" in result.output
    assert "  uv sync\n" not in result.output
    assert "record changes under [Unreleased] in libs/data_utils/CHANGELOG.md" in result.output
    assert "Welcome aboard, data-utils." in result.output


def test_new_from_inside_a_member(
    nostromo: pathlib.Path, new: Callable[..., testing.Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    """From a directory deep inside the workspace, the member still lands under the root."""
    # GIVEN the current directory is inside a member
    assert new("apps/web", "-y", "--no-sync").exit_code == 0
    monkeypatch.chdir(nostromo / "apps" / "web" / "src" / "web")

    # WHEN adding another member
    result = new("libs/engine", "-y", "--no-sync")

    # THEN it is created relative to the workspace root
    assert result.exit_code == 0, result.output
    assert (nostromo / "libs" / "engine" / "pyproject.toml").is_file()


def test_new_in_a_new_group(nostromo: pathlib.Path, new: Callable[..., testing.Result]) -> None:
    """A member in a group the workspace does not cover adds the group to the root."""
    # GIVEN a workspace whose members are apps, libs and services

    # WHEN adding a member under tools
    result = new("tools/codegen", "-y", "--no-sync")

    # THEN tools/* is a members glob, tools a test path, and the edit is listed
    assert result.exit_code == 0, result.output
    root = _toml(nostromo)
    assert root["tool"]["uv"]["workspace"]["members"][-1] == "tools/*"
    assert root["tool"]["pytest"]["testpaths"][-1] == "tools"
    assert "  ~ pyproject.toml (members: + tools/*)\n" in result.output
    assert "  uv sync\n" in result.output


def test_new_asks_before_creating_a_group(
    nostromo: pathlib.Path, new: Callable[..., testing.Result]
) -> None:
    """A new group is confirmed first; no (the default) asks for the member again."""
    # GIVEN a workspace with apps, libs and services, and a typo in the group
    answers = [
        "",  # the new group apss: no, the default
        "apps/web",  # the corrected member
        "",  # the group's default deploy kinds
        "",  # no description
        "y",  # confirm
    ]

    # WHEN adding apss/web interactively
    result = new("apss/web", "--no-sync", input="\n".join(answers) + "\n")

    # THEN it asked about the group, and the member went into apps instead
    assert result.exit_code == 0, result.output
    assert "'apss' is a new group: create apss/ and add apss/* to the members? [y/N]" in (
        result.output
    )
    assert (nostromo / "apps" / "web" / "pyproject.toml").is_file()
    assert not (nostromo / "apss").exists()
    assert "apss" not in (nostromo / "pyproject.toml").read_text()


def test_new_creates_a_confirmed_group(
    nostromo: pathlib.Path, new: Callable[..., testing.Result]
) -> None:
    """Saying yes to a new group creates the member there, and asks nothing about it again."""
    # GIVEN a workspace whose members are apps, libs and services

    # WHEN adding tools/codegen interactively and saying yes to every question
    result = new("tools/codegen", "--no-sync", input="y\n\n\ny\n")

    # THEN the group was asked about once and added to the members
    assert result.exit_code == 0, result.output
    assert result.output.count("is a new group") == 1
    assert _toml(nostromo)["tool"]["uv"]["workspace"]["members"][-1] == "tools/*"


def test_new_interactive_reprompts_until_valid(
    nostromo: pathlib.Path, new: Callable[..., testing.Result]
) -> None:
    """Bad answers are explained and asked again; the changes are listed before confirming."""
    # GIVEN a workspace with web, and answers with mistakes in between
    assert new("apps/web", "-y", "--no-sync").exit_code == 0
    answers = [
        "data-utils",  # rejected: no group
        "libs/web",  # rejected: taken
        "libs/data-utils",
        "lambda",  # rejected: not a deploy kind
        "",  # the group's default: none
        "Shared data helpers",
        "bishop",  # rejected: not a member
        "web",
        "y",  # confirm
    ]

    # WHEN answering the prompts
    result = new("--no-sync", input="\n".join(answers) + "\n")

    # THEN each mistake was explained, the members shown, and the good answers used
    assert result.exit_code == 0, result.output
    assert "Members live in: apps/*, libs/*, services/*" in result.output
    assert "give the new member as group/name" in result.output
    assert "a member named 'web' already exists, in apps/web" in result.output
    assert "'lambda' is not a deploy kind" in result.output
    assert "  web (apps/web)\n" in result.output
    assert "'bishop' is not a member of this workspace (members: web)" in result.output
    assert result.output.count("+ libs/data_utils/pyproject.toml") == 1  # listed once, before
    assert _toml(nostromo / "apps" / "web")["project"]["dependencies"] == ["data-utils"]


def test_new_can_be_declined(nostromo: pathlib.Path, new: Callable[..., testing.Result]) -> None:
    """Declining the confirmation creates and edits nothing."""
    # GIVEN an empty workspace: only the new group, deploy kinds, description and
    # confirmation are asked

    # WHEN accepting the new group, taking the defaults and declining at the end
    result = new("tools/codegen", input="y\n\n\nn\n")

    # THEN nothing was created or edited
    assert result.exit_code == 1
    assert not (nostromo / "tools").exists()
    assert "tools/*" not in (nostromo / "pyproject.toml").read_text()


def test_new_with_a_project_template(
    nostromo: pathlib.Path, new: Callable[..., testing.Result]
) -> None:
    """Configured layers replace mothership's; unused questions are skipped; release files added."""
    # GIVEN a project base without a description, changelog or scope file, and an image
    # layer with only a Dockerfile, which replaces mothership's whole image layer
    template = nostromo / "templates" / "member"
    (template / "src" / "{{ module }}").mkdir(parents=True)
    (template / "pyproject.toml.jinja").write_text('[project]\nname = "{{ name }}"\n')
    (template / "src" / "{{ module }}" / "__init__.py").write_text("")
    image = nostromo / "templates" / "member-image"
    image.mkdir()
    (image / "Dockerfile.jinja").write_text("FROM python:{{ python }}\n")
    root_toml = nostromo / "pyproject.toml"
    root_toml.write_text(
        root_toml.read_text().replace('# templates = "templates"', 'templates = "templates"')
    )

    # WHEN adding a member interactively, with only the confirmation to answer
    result = new("libs/engine", "--deploy", "image", "--no-sync", input="y\n")

    # THEN the template's files and mothership's release files were written
    assert result.exit_code == 0, result.output
    assert "Description" not in result.output
    member = nostromo / "libs" / "engine"
    files = sorted(p.relative_to(member).as_posix() for p in member.rglob("*") if p.is_file())
    assert files == [
        "CHANGELOG.md",
        "Dockerfile",
        "pyproject.toml",
        "release_scope.env",
        "src/engine/__init__.py",
    ]
    assert (member / "Dockerfile").read_text() == "FROM python:3.14\n"


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"README.md.jinja": "{{ team }}"}, "uses unknown variables: team"),
        ({"README.md": "plain"}, "the member template has no pyproject.toml"),
    ],
    ids=["unknown-variable", "no-pyproject"],
)
def test_new_refuses_an_unusable_template(
    nostromo: pathlib.Path,
    new: Callable[..., testing.Result],
    files: dict[str, str],
    message: str,
) -> None:
    """A template that cannot make a member stops new before anything is written."""
    # GIVEN a template directory that cannot make a member: `files`
    templates = nostromo.parent / "templates"
    (templates / "member").mkdir(parents=True)
    for name, content in files.items():
        (templates / "member" / name).write_text(content)

    # WHEN adding a member with it
    result = new("libs/engine", "-t", str(templates), "-y", "--no-sync")

    # THEN it stops with the reason and writes nothing
    assert result.exit_code == 1
    assert message in result.output
    assert not (nostromo / "libs" / "engine").exists()


def test_new_outside_a_workspace(
    new: Callable[..., testing.Result], tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Outside a workspace, new stops and suggests `mother init`."""
    # GIVEN a directory outside any workspace
    monkeypatch.chdir(tmp_path)

    # WHEN adding a member there
    result = new("libs/engine", "-y")

    # THEN it stops and points at init
    assert result.exit_code == 1
    assert "No uv workspace found in" in result.output
    assert "mother init" in result.output


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["-y"], "give the new member as group/name"),
        (["libs/engine", "--dependents", "bishop", "-y"], "'bishop' is not a member"),
        (["libs/engine", "--deploy", "lambda", "-y"], "'lambda' is not a deploy kind"),
    ],
    ids=["no-member", "unknown-dependent", "unknown-deploy-kind"],
)
def test_new_rejects_bad_values_without_prompting(
    nostromo: pathlib.Path, new: Callable[..., testing.Result], args: list[str], message: str
) -> None:
    """With `--yes`, a missing member or an unknown dependent is a usage error."""
    # GIVEN arguments that cannot be used: `args`

    # WHEN running new without prompting
    result = new(*args)

    # THEN it stops with a usage error that says why
    assert result.exit_code == 2
    assert message in result.output
    assert not (nostromo / "libs" / "engine").exists()


def test_new_never_overwrites(nostromo: pathlib.Path, new: Callable[..., testing.Result]) -> None:
    """An existing file stops new before anything is written, and stays untouched."""
    # GIVEN a member directory that already has a README.md
    (nostromo / "libs" / "engine").mkdir()
    (nostromo / "libs" / "engine" / "README.md").write_text("mine\n")

    # WHEN adding the member there
    result = new("libs/engine", "-y", "--no-sync")

    # THEN it refuses, names the file and leaves it untouched
    assert result.exit_code == 1
    assert "✗ Refusing to overwrite existing files:\n  - libs/engine/README.md\n" in result.output
    assert (nostromo / "libs" / "engine" / "README.md").read_text() == "mine\n"
    assert not (nostromo / "libs" / "engine" / "pyproject.toml").exists()


@pytest.mark.parametrize(
    ("answer", "messages"),
    [
        (None, ["uv not found"]),
        (results.CommandResult(1, stderr="no network"), ["`uv sync` failed", "no network"]),
    ],
    ids=["missing", "failed"],
)
def test_new_sync_problems_are_warnings(
    nostromo: pathlib.Path,
    runner: testing.CliRunner,
    make_cli: MakeCli,
    answer: results.CommandResult | None,
    messages: list[str],
) -> None:
    """A missing or failing uv is a warning: the member is still added."""
    # GIVEN uv is missing (None) or fails: `answer`
    app = make_cli({"uv sync": answer}).app

    # WHEN adding a member with sync
    result = runner.invoke(app, ["new", "libs/engine", "-y"])

    # THEN it still succeeds, warns, and suggests uv sync
    assert result.exit_code == 0, result.output
    assert (nostromo / "libs" / "engine" / "pyproject.toml").is_file()
    for message in messages:
        assert message in result.output
    assert "  uv sync\n" in result.output


def test_new_follows_the_group_default_and_reminds_of_dockerfiles(
    nostromo: pathlib.Path, new: Callable[..., testing.Result]
) -> None:
    """A group's default deploy is used, and existing images get the lines to add."""
    # GIVEN apps deployed as images by default, and an app called web
    root_toml = nostromo / "pyproject.toml"
    root_toml.write_text(root_toml.read_text().replace("# apps = ", "apps = "))
    assert new("apps/web", "-y", "--no-sync").exit_code == 0

    # WHEN adding a library that web depends on
    result = new("libs/data-utils", "--dependents", "web", "-y", "--no-sync")

    # THEN web is an image with a Dockerfile, and is reminded to copy the library
    assert result.exit_code == 0, result.output
    assert _toml(nostromo / "apps" / "web")["tool"]["mothership"]["deploy"] == ["image"]
    assert (nostromo / "apps" / "web" / "Dockerfile").is_file()
    assert "(deploy: none)" in result.output
    assert "! apps/web/Dockerfile lists every member: add libs/data_utils\n" in result.output
    assert (
        "  COPY libs/data_utils/pyproject.toml libs/data_utils/README.md libs/data_utils/\n"
        "  COPY libs/data_utils/src libs/data_utils/src\n"
    ) in result.output


@pytest.mark.usefixtures("nostromo")
def test_new_reminds_images_that_do_not_depend_on_it(new: Callable[..., testing.Result]) -> None:
    """An image that does not depend on the new member only needs its project files."""
    # GIVEN an image app called web
    assert new("apps/web", "--deploy", "image", "-y", "--no-sync").exit_code == 0

    # WHEN adding a wheel that nothing depends on
    result = new("libs/engine", "--deploy", "wheel", "-y", "--no-sync")

    # THEN web is reminded of the project files only
    assert result.exit_code == 0, result.output
    assert "  COPY libs/engine/pyproject.toml libs/engine/README.md libs/engine/\n" in result.output
    assert "COPY libs/engine/src" not in result.output
