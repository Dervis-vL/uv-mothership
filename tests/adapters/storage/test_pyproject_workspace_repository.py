"""Tests for `mothership.adapters.storage.pyproject_workspace_repository`, on real files."""

import pathlib
import textwrap
import tomllib

import pytest

from mothership.adapters.storage import pyproject_workspace_repository as repository
from mothership.domain import constants, enums, exceptions, models

pytestmark = pytest.mark.unit

ROOT_TOML = """\
# The ship's computer.
[tool.uv.workspace]
members = [
    "apps/*",
    "libs/*",
]
exclude = ["libs/legacy_*"]

[tool.pytest]
testpaths = ["apps", "libs"]
"""


def _write(path: pathlib.Path, text: str) -> pathlib.Path:
    """Write a file, creating its directory, and return its path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def _member(root: pathlib.Path, path: str, name: str, tool: str = "") -> None:
    """Write a minimal member at a path relative to the root, with extra TOML."""
    _write(
        root / path / "pyproject.toml",
        f'[project]\nname = "{name}"\ndependencies = []\n' + tool,
    )


@pytest.fixture
def nostromo(tmp_path: pathlib.Path) -> pathlib.Path:
    """A workspace with members in apps and libs, and directories that are not members."""
    _write(tmp_path / "pyproject.toml", ROOT_TOML)
    _member(tmp_path, "apps/web", "Web", '[tool.mothership]\ndeploy = ["image"]\n')
    _member(tmp_path, "libs/data_utils", "data_utils")
    _member(tmp_path, "libs/legacy_io", "legacy-io")  # excluded
    _write(tmp_path / "libs/notes/README.md", "not a project\n")  # no pyproject.toml
    _write(tmp_path / "libs/tooling/pyproject.toml", "[tool.ruff]\n")  # no [project] name
    _member(tmp_path, "services/core", "core")  # not covered by the globs
    return tmp_path


@pytest.fixture
def repo() -> repository.PyprojectWorkspaceRepository:
    """The repository under test."""
    return repository.PyprojectWorkspaceRepository()


def test_find_root_from_a_member(
    repo: repository.PyprojectWorkspaceRepository, nostromo: pathlib.Path
) -> None:
    """The root is found from a directory deep in a member, skipping the member's own file."""
    # GIVEN a directory inside a member, whose pyproject.toml is not a workspace root
    start = nostromo / "apps" / "web" / "src"
    start.mkdir()

    # WHEN looking for the root
    root = repo.find_root(start)

    # THEN it is the workspace root
    assert root == nostromo.resolve()


def test_find_root_outside_a_workspace(
    repo: repository.PyprojectWorkspaceRepository, tmp_path: pathlib.Path
) -> None:
    """Outside a workspace, the search fails, naming where it started."""
    # GIVEN a project that is not a workspace root
    _write(tmp_path / "pyproject.toml", '[project]\nname = "ash"\n')

    # WHEN looking for the root
    with pytest.raises(exceptions.WorkspaceNotFoundError) as exc:
        repo.find_root(tmp_path)

    # THEN the error names the start
    assert exc.value.start == tmp_path.resolve()


def test_invalid_toml_is_a_config_error(
    repo: repository.PyprojectWorkspaceRepository, tmp_path: pathlib.Path
) -> None:
    """A `pyproject.toml` that is not valid TOML is reported with its path."""
    # GIVEN a broken pyproject.toml
    path = _write(tmp_path / "pyproject.toml", "[tool.uv\n")

    # WHEN looking for the root
    with pytest.raises(exceptions.ConfigError) as exc:
        repo.find_root(tmp_path)

    # THEN the error names the file
    assert str(exc.value).startswith(f"{path.resolve()} is not valid TOML")


def test_get_reads_the_members_and_the_config(
    repo: repository.PyprojectWorkspaceRepository, nostromo: pathlib.Path
) -> None:
    """Members are the covered, not excluded directories with a named project."""
    # GIVEN the workspace, with a Python version and mothership config
    _write(nostromo / ".python-version", "cpython@3.13.1\n")
    with (nostromo / "pyproject.toml").open("a") as file:
        file.write('[tool.mothership.release]\nchangelog = "HISTORY.md"\n')
        file.write('[tool.mothership.new]\ntemplates = "templates"\n')
        file.write('[tool.mothership.groups]\napps = { deploy = ["image"] }\nlibs = {}\n')

    # WHEN reading it
    workspace = repo.get(nostromo)

    # THEN it has the right members, normalised, and the config
    assert workspace.members == (
        models.Member(
            models.ProjectName("web"),
            pathlib.PurePosixPath("apps/web"),
            enums.DeployKind.parse("image"),
        ),
        models.Member(models.ProjectName("data-utils"), pathlib.PurePosixPath("libs/data_utils")),
    )
    assert workspace.patterns == ("apps/*", "libs/*")
    assert workspace.exclude == ("libs/legacy_*",)
    assert workspace.python == "3.13"
    assert workspace.release == models.ReleaseConfig(changelog="HISTORY.md")
    assert workspace.templates == pathlib.PurePosixPath("templates")
    assert workspace.groups == (
        models.Group("apps", enums.DeployKind.IMAGE),
        models.Group("libs"),
    )


def test_get_reads_versions_and_excluded_projects(
    repo: repository.PyprojectWorkspaceRepository, nostromo: pathlib.Path
) -> None:
    """Members carry their version, and projects that `exclude` takes out are kept apart."""
    # GIVEN web at 1.2.0, data-utils with a dynamic version, and legacy-io excluded
    _write(nostromo / "apps/web/pyproject.toml", '[project]\nname = "web"\nversion = "1.2.0"\n')
    _write(
        nostromo / "libs/data_utils/pyproject.toml",
        '[project]\nname = "data-utils"\ndynamic = ["version"]\n',
    )

    # WHEN reading the workspace
    workspace = repo.get(nostromo)

    # THEN the members have their versions, and legacy-io is excluded, not a member
    assert [(str(m.name), m.version) for m in workspace.members] == [
        ("web", "1.2.0"),
        ("data-utils", None),
    ]
    assert workspace.excluded == (
        models.Member(models.ProjectName("legacy-io"), pathlib.PurePosixPath("libs/legacy_io")),
    )


@pytest.mark.parametrize("python_version", [None, "system\n"], ids=["missing", "no-version"])
def test_get_without_a_python_version(
    repo: repository.PyprojectWorkspaceRepository,
    nostromo: pathlib.Path,
    python_version: str | None,
) -> None:
    """Without a usable `.python-version`, the workspace Python is init's default."""
    # GIVEN no .python-version, or one without a version: `python_version`
    if python_version is not None:
        _write(nostromo / ".python-version", python_version)

    # WHEN reading the workspace
    workspace = repo.get(nostromo)

    # THEN its Python is the default, and the other config too
    assert workspace.python == str(constants.PYTHON_OPTION.default)
    assert workspace.release == models.ReleaseConfig()
    assert workspace.templates is None
    assert workspace.groups == ()


@pytest.mark.parametrize(
    ("member", "groups", "message"),
    [
        (
            '[tool.mothership]\ndeploy = "image"\n',
            "",
            "deploy must be a list such as [\"image\"], found 'image'",
        ),
        ('[tool.mothership]\ndeploy = ["lambda"]\n', "", "'lambda' is not a deploy kind"),
        ("", '[tool.mothership.groups]\napps = "image"\n', "found 'image'"),
        (
            "",
            '[tool.mothership.groups]\nApps = { deploy = ["image"] }\n',
            "[tool.mothership.groups] 'Apps' is not a valid directory name",
        ),
    ],
    ids=["member-not-a-list", "member-unknown-kind", "group-not-a-table", "group-bad-name"],
)
def test_bad_deploy_settings_are_config_errors(
    repo: repository.PyprojectWorkspaceRepository,
    tmp_path: pathlib.Path,
    member: str,
    groups: str,
    message: str,
) -> None:
    """A bad deploy setting or group name is reported with its file."""
    # GIVEN a member or group with a bad setting: `member`, `groups`
    _write(tmp_path / "pyproject.toml", '[tool.uv.workspace]\nmembers = ["apps/*"]\n' + groups)
    _member(tmp_path, "apps/web", "web", member)

    # WHEN reading the workspace
    with pytest.raises(exceptions.ConfigError) as exc:
        repo.get(tmp_path)

    # THEN the error names the file and the problem
    assert "pyproject.toml: " in str(exc.value)
    assert message in str(exc.value)


def test_add_group_extends_the_members_and_testpaths(
    repo: repository.PyprojectWorkspaceRepository, nostromo: pathlib.Path
) -> None:
    """A new group is appended to the members and pytest's testpaths; the rest stays."""
    # GIVEN the workspace
    workspace = repo.get(nostromo)

    # WHEN adding the tools group
    repo.add_group(workspace, "tools")

    # THEN both lists grew, formatting and comments kept
    assert (nostromo / "pyproject.toml").read_text() == ROOT_TOML.replace(
        '    "libs/*",\n', '    "libs/*",\n    "tools/*",\n'
    ).replace('testpaths = ["apps", "libs"]', 'testpaths = ["apps", "libs", "tools"]')


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            '[tool.uv.workspace]\n\n[tool.pytest.ini_options]\ntestpaths = ["libs"]\n',
            {"members": ["tools/*"], "testpaths": ["libs", "tools"]},
        ),
        (
            '[tool.uv.workspace]\nmembers = []\n\n[tool.pytest]\naddopts = ["-ra"]\n',
            {"members": ["tools/*"], "testpaths": None},
        ),
        (
            '[tool.uv.workspace]\nmembers = []\n\n[tool.pytest]\ntestpaths = ["tools"]\n',
            {"members": ["tools/*"], "testpaths": ["tools"]},
        ),
    ],
    ids=["ini-options", "no-testpaths", "already-tested"],
)
def test_add_group_handles_other_layouts(
    repo: repository.PyprojectWorkspaceRepository,
    tmp_path: pathlib.Path,
    before: str,
    after: dict[str, object],
) -> None:
    """Members are created if missing; testpaths are extended only where set and needed."""
    # GIVEN a root pyproject.toml in another layout: `before`
    _write(tmp_path / "pyproject.toml", before)

    # WHEN adding the tools group
    repo.add_group(repo.get(tmp_path), "tools")

    # THEN the members and testpaths are as expected
    pytest_config = tomllib.loads((tmp_path / "pyproject.toml").read_text())["tool"]["pytest"]
    testpaths = pytest_config.get(
        "testpaths", pytest_config.get("ini_options", {}).get("testpaths")
    )
    toml = tomllib.loads((tmp_path / "pyproject.toml").read_text())
    assert {"members": toml["tool"]["uv"]["workspace"]["members"], "testpaths": testpaths} == after


def test_add_dependency_to_a_bare_member(
    repo: repository.PyprojectWorkspaceRepository, nostromo: pathlib.Path
) -> None:
    """A member without dependencies or sources gets both, under a `[tool.uv.sources]` header."""
    # GIVEN web, with no dependencies and no tool tables
    workspace = repo.get(nostromo)
    web = workspace.members[0]

    # WHEN making web depend on engine
    repo.add_dependency(workspace, web, models.ProjectName("engine"))

    # THEN web has the dependency, sourced from the workspace
    assert (nostromo / "apps/web/pyproject.toml").read_text() == (
        '[project]\nname = "Web"\ndependencies = ["engine"]\n'
        '[tool.mothership]\ndeploy = ["image"]\n\n'
        "[tool.uv.sources]\nengine = { workspace = true }\n"
    )


def test_add_dependency_keeps_what_is_there(
    repo: repository.PyprojectWorkspaceRepository, tmp_path: pathlib.Path
) -> None:
    """Existing dependencies and sources are kept, and a dependency is never listed twice."""
    # GIVEN a member that already lists engine, without a source for it
    _write(tmp_path / "pyproject.toml", '[tool.uv.workspace]\nmembers = ["apps/*"]\n')
    _write(
        tmp_path / "apps/web/pyproject.toml",
        """\
        [project]
        name = "web"
        dependencies = [
            "httpx>=0.28",  # http client
            "Engine[fast]>=1",
        ]

        [tool.uv.sources]
        core = { workspace = true }
        """,
    )
    workspace = repo.get(tmp_path)

    # WHEN making web depend on engine
    repo.add_dependency(workspace, workspace.members[0], models.ProjectName("engine"))

    # THEN only the source is added, after the existing one, with the comment kept
    text = (tmp_path / "apps/web/pyproject.toml").read_text()
    assert '    "httpx>=0.28",  # http client\n    "Engine[fast]>=1",\n]' in text
    assert text.endswith("core = { workspace = true }\nengine = { workspace = true }\n")


@pytest.mark.parametrize(
    ("tool", "expected"),
    [
        ("", '[tool.mothership]\ndeploy = ["wheel", "image"]\n'),
        (
            "[tool.mothership]\n# kept\ndeploy = []\n",
            '[tool.mothership]\n# kept\ndeploy = ["wheel", "image"]\n',
        ),
    ],
    ids=["missing", "other-kinds"],
)
def test_record_deploy_sets_the_kinds(
    repo: repository.PyprojectWorkspaceRepository,
    nostromo: pathlib.Path,
    tool: str,
    expected: str,
) -> None:
    """The member's deploy kinds are set, adding the table if needed and keeping comments."""
    # GIVEN a member without, or with other, deploy kinds: `tool`
    _member(nostromo, "libs/engine", "engine", tool)

    # WHEN recording that it is a wheel and an image
    repo.record_deploy(
        repo.get(nostromo),
        pathlib.PurePosixPath("libs/engine"),
        enums.DeployKind.parse("image,wheel"),
    )

    # THEN its pyproject.toml says so
    text = (nostromo / "libs/engine/pyproject.toml").read_text()
    assert (
        text.removeprefix('[project]\nname = "engine"\ndependencies = []\n').lstrip("\n")
        == expected
    )


def test_record_deploy_leaves_a_matching_file_alone(
    repo: repository.PyprojectWorkspaceRepository, nostromo: pathlib.Path
) -> None:
    """A member that already records its deploy kinds is not rewritten."""
    # GIVEN web, an image, written in its own style
    path = nostromo / "apps/web/pyproject.toml"
    path.write_text(path.read_text().replace('deploy = ["image"]', "deploy = [ 'image' ]"))
    before = path.read_text()

    # WHEN recording that it is an image
    repo.record_deploy(
        repo.get(nostromo), pathlib.PurePosixPath("apps/web"), enums.DeployKind.parse("image")
    )

    # THEN the file is unchanged
    assert path.read_text() == before
