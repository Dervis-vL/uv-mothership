"""Tests for `mothership.adapters.templates.jinja_renderer`, with the bundled templates."""

import pathlib
import tomllib

import pytest

from mothership.adapters.templates import jinja_renderer
from mothership.domain import constants, enums, exceptions
from mothership.domain.models import member_spec, planned_file, values, workspace, workspace_spec

pytestmark = pytest.mark.unit


def _workspace(spec: workspace_spec.WorkspaceSpec, uv_version: str | None = None) -> dict[str, str]:
    """Render the bundled workspace templates for `spec`, keyed by output path."""
    context = {
        **spec.template_context(),
        **workspace.ReleaseConfig().template_context(),
        "uv_version": uv_version,
        "mothership_version": "0.2.0",
    }
    rendered = jinja_renderer.JinjaTemplateRenderer().render(enums.TemplateKind.WORKSPACE, context)
    return {str(planned.path): planned.content for planned in rendered}


def test_workspace_files() -> None:
    """The workspace templates produce the four root files."""
    # GIVEN a spec with only a name
    spec = workspace_spec.WorkspaceSpec(name=values.ProjectName("nostromo"))

    # WHEN rendering the workspace templates
    files = _workspace(spec)

    # THEN the four root files are there, with the chosen Python
    assert sorted(files) == [".gitignore", ".python-version", "README.md", "pyproject.toml"]
    assert files[".python-version"] == f"{spec.python.value}\n"


def test_root_pyproject_is_a_virtual_uv_workspace() -> None:
    """The root pyproject.toml is a virtual uv workspace with the user's choices."""
    # GIVEN a spec with a choice for everything
    spec = workspace_spec.WorkspaceSpec(
        name=values.ProjectName("nostromo"),
        python=values.PythonVersion("3.13"),
        groups=values.GroupNames(("libs", "services")),
        coverage=values.CoverageThreshold(95),
    )

    # WHEN rendering the root pyproject.toml
    toml = tomllib.loads(_workspace(spec, uv_version="0.13.14")["pyproject.toml"])

    # THEN it is a virtual workspace with those choices and the dev tools
    assert "project" not in toml
    assert "package" not in toml["tool"]["uv"]
    assert toml["tool"]["uv"]["required-version"] == ">=0.13.14"
    assert toml["tool"]["uv"]["workspace"]["members"] == ["libs/*", "services/*"]
    dev = toml["dependency-groups"]["dev"]
    assert "uv-mothership>=0.2.0" in dev
    assert {d.split(">=")[0] for d in dev} >= {"pytest", "pytest-env", "bump-my-version"}
    assert toml["tool"]["pytest"]["testpaths"] == ["libs", "services"]
    assert toml["tool"]["coverage"]["report"]["fail_under"] == 95
    assert toml["tool"]["mothership"]["release"]["scope-variable"] == "RELEASE"
    assert toml["tool"]["mothership"]["new"] == {}
    assert toml["tool"]["mothership"]["groups"] == {}


def test_unknown_uv_version_is_left_out() -> None:
    """Without a known uv version, no `required-version` is pinned."""
    # GIVEN no known uv version
    spec = workspace_spec.WorkspaceSpec(name=values.ProjectName("x"))

    # WHEN rendering the root pyproject.toml
    toml = tomllib.loads(_workspace(spec, uv_version=None)["pyproject.toml"])

    # THEN it does not pin a uv version
    assert "required-version" not in toml["tool"]["uv"]


def test_readme_lists_the_groups() -> None:
    """The README shows the layout and names every member group."""
    # GIVEN a spec with three groups
    spec = workspace_spec.WorkspaceSpec(
        name=values.ProjectName("nostromo"),
        groups=values.GroupNames(("apps", "libs", "services")),
    )

    # WHEN rendering the README
    readme = _workspace(spec)["README.md"]

    # THEN it shows the groups in the layout and in the text
    assert readme.startswith("# nostromo\n\nA Python monorepo")
    assert "├── apps/            # members" in readme
    assert "`apps/`, `libs/`, `services/`" in readme


def test_readme_keeps_long_group_names_whole() -> None:
    """A group name longer than the layout column is kept whole, not cut."""
    # GIVEN a group name longer than the layout's column
    spec = workspace_spec.WorkspaceSpec(
        name=values.ProjectName("x"), groups=values.GroupNames(("a_very_long_group_name",))
    )

    # WHEN rendering the README
    readme = _workspace(spec)["README.md"]

    # THEN the name is not cut off
    assert "a_very_long_group_name/# members" in readme


@pytest.mark.parametrize(
    ("template_path", "expected"),
    [
        ("dot-gitignore", ".gitignore"),
        ("a/dot-env.jinja", "a/.env"),
        ("README.md", "README.md"),
    ],
)
def test_output_path_rules(template_path: str, expected: str) -> None:
    """`dot-` becomes `.`, `.jinja` is dropped, and other names are kept."""
    # GIVEN a template path: `template_path`

    # WHEN working out where it is written
    output = jinja_renderer.JinjaTemplateRenderer.output_path(pathlib.PurePosixPath(template_path))

    # THEN dot- becomes a dot and .jinja is dropped
    assert output == pathlib.PurePosixPath(expected)


def test_toml_filter_escapes() -> None:
    """The `toml` filter quotes and escapes a value as a TOML string."""
    # GIVEN text with quotes and non-ASCII characters
    value = 'Pizza "map" — ✓'

    # WHEN quoting it for TOML
    quoted = jinja_renderer.JinjaTemplateRenderer.toml_string(value)

    # THEN the quotes are escaped and the rest kept
    assert quoted == '"Pizza \\"map\\" — ✓"'


def test_paths_are_templates_too(tmp_path: pathlib.Path) -> None:
    """Directory and file names are rendered as templates as well as file contents."""
    # GIVEN a template tree with a templated directory name and a dotfile
    tree = tmp_path / enums.TemplateKind.WORKSPACE.value
    (tree / "{{ module }}").mkdir(parents=True)
    (tree / "{{ module }}" / "__init__.py.jinja").write_text("NAME = {{ module | toml }}\n")
    (tree / "dot-env").write_text("A=1\n")
    renderer = jinja_renderer.JinjaTemplateRenderer(tmp_path)

    # WHEN rendering the tree
    rendered = renderer.render(enums.TemplateKind.WORKSPACE, {"module": "sulaco"})

    # THEN folder and file names are rendered too
    assert rendered == [
        planned_file.PlannedFile(pathlib.PurePosixPath(".env"), "A=1\n"),
        planned_file.PlannedFile(pathlib.PurePosixPath("sulaco/__init__.py"), 'NAME = "sulaco"\n'),
    ]


def _member_context(deploy: str = "wheel", **overrides: object) -> dict[str, object]:
    """A member template context for `data-utils`, with some values replaced."""
    spec = member_spec.MemberSpec(
        path=values.MemberPath.parse("libs/data-utils"),
        description="Shared data helpers",
        deploy=enums.DeployKind.parse(deploy),
    )
    web = workspace.Member(values.ProjectName("web"), pathlib.PurePosixPath("apps/web"))
    context = spec.template_context(
        workspace=workspace.Workspace(root=pathlib.Path("/nostromo"), members=(web,)),
        author=values.Author("Ellen Ripley", "ripley@nostromo.test"),
        build_backend=values.BuildBackend("0.13.15"),
        repository=values.RepositoryUrl("https://github.com/weyland/nostromo"),
    )
    return {**context, **overrides}


def _member(
    layer: enums.TemplateKind = enums.TemplateKind.MEMBER,
    deploy: str = "wheel",
    **overrides: object,
) -> dict[str, str]:
    """Render one of mothership's member template layers, keyed by output path."""
    rendered = jinja_renderer.JinjaTemplateRenderer().render(
        layer, _member_context(deploy, **overrides)
    )
    return {str(planned.path): planned.content for planned in rendered}


def test_member_files() -> None:
    """The member template makes a package with tests, a changelog and a release scope."""
    # GIVEN the context of a new member

    # WHEN rendering mothership's member template
    files = _member()

    # THEN every file is there, ready for the release checks
    assert sorted(files) == [
        "CHANGELOG.md",
        "README.md",
        "pyproject.toml",
        "release_scope.env",
        "src/data_utils/__init__.py",
        "src/data_utils/py.typed",
        "tests/test_data_utils.py",
    ]
    assert (
        "## [Unreleased]\n\n### Added\n\n- First version of data-utils.\n" in files["CHANGELOG.md"]
    )
    assert files["release_scope.env"] == "RELEASE=minor\n"
    assert files["src/data_utils/__init__.py"] == '"""Shared data helpers."""\n'
    assert "import data_utils\n" in files["tests/test_data_utils.py"]
    assert files["README.md"].startswith("# data-utils\n\nShared data helpers\n\nA member")


def test_member_pyproject() -> None:
    """The member's pyproject.toml is a buildable project, versioned with bump-my-version."""
    # GIVEN the context of a new member

    # WHEN rendering its pyproject.toml
    toml = tomllib.loads(_member()["pyproject.toml"])

    # THEN it has the project, build backend and versioning settings
    assert toml["project"] == {
        "name": "data-utils",
        "version": "0.0.0",
        "description": "Shared data helpers",
        "readme": "README.md",
        "requires-python": ">=3.14",
        "authors": [{"name": "Ellen Ripley", "email": "ripley@nostromo.test"}],
        "classifiers": [
            "Programming Language :: Python :: 3",
            "Programming Language :: Python :: 3.14",
            "Typing :: Typed",
        ],
        "dependencies": [],
        "urls": {"Repository": "https://github.com/weyland/nostromo"},
    }
    assert toml["tool"]["mothership"] == {"deploy": ["wheel"]}
    assert toml["build-system"]["requires"] == ["uv_build>=0.13.15,<0.14"]
    bump = toml["tool"]["bumpversion"]
    assert bump["current_version"] == "0.0.0"
    assert bump["tag_name"] == "data-utils/v{new_version}"
    assert [f["filename"] for f in bump["files"]] == [
        "pyproject.toml",
        "CHANGELOG.md",
        "release_scope.env",
    ]


@pytest.mark.parametrize(
    ("author_name", "author_email", "authors"),
    [("", "", None), ("Dallas", "", [{"name": "Dallas"}])],
    ids=["unknown", "name-only"],
)
def test_member_authors(author_name: str, author_email: str, authors: object) -> None:
    """Authors are left out when unknown, and the email when only the name is known."""
    # GIVEN an author that is not (fully) known: `author_name`, `author_email`

    # WHEN rendering the member's pyproject.toml
    toml = tomllib.loads(
        _member(author_name=author_name, author_email=author_email)["pyproject.toml"]
    )

    # THEN the authors are left out or have only a name
    assert toml["project"].get("authors") == authors


def test_member_description_is_quoted() -> None:
    """A description with quotes stays valid TOML and a valid docstring."""
    # GIVEN a description with quotes that ends in a full stop
    description = 'The "Ash" """science""" module.'

    # WHEN rendering the member
    files = _member(description=description)

    # THEN the TOML keeps it whole and the docstring is not broken
    assert tomllib.loads(files["pyproject.toml"])["project"]["description"] == description
    compile(files["src/data_utils/__init__.py"], "__init__.py", "exec")


def test_member_without_description() -> None:
    """Without a description, the docstring names the package and the README skips it."""
    # GIVEN an empty description

    # WHEN rendering the member
    files = _member(description="")

    # THEN the docstring and README fall back to the name
    assert files["src/data_utils/__init__.py"] == '"""The data-utils package."""\n'
    assert files["README.md"].startswith("# data-utils\n\nA member")


@pytest.mark.parametrize(
    ("deploy", "repository_url"),
    [("image", "https://github.com/weyland/nostromo"), ("wheel", "")],
    ids=["not-a-wheel", "no-repository"],
)
def test_member_urls_only_for_a_wheel_with_a_repository(deploy: str, repository_url: str) -> None:
    """`[project.urls]` is written only for a wheel, and only if the repository is known."""
    # GIVEN a member that is not a wheel, or a wheel without a known repository

    # WHEN rendering its pyproject.toml
    toml = tomllib.loads(_member(deploy=deploy, repository_url=repository_url)["pyproject.toml"])

    # THEN it has no urls, and records its deploy kinds
    assert "urls" not in toml["project"]
    assert toml["tool"]["mothership"]["deploy"] == [deploy]


def test_image_layer() -> None:
    """The image layer adds a Dockerfile listing every member, an entry point and its test."""
    # GIVEN the context of an image member, in a workspace with web

    # WHEN rendering the image layer
    files = _member(enums.TemplateKind.MEMBER_IMAGE, deploy="image")

    # THEN the Dockerfile copies every member's project files, its own source, and runs it
    assert sorted(files) == [
        "Dockerfile",
        "src/data_utils/__main__.py",
        "tests/test_data_utils_main.py",
    ]
    dockerfile = files["Dockerfile"]
    assert "FROM python:3.14-slim AS builder\n" in dockerfile
    assert "COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/uv\n" in dockerfile
    assert (
        "COPY apps/web/pyproject.toml apps/web/README.md apps/web/\n"
        "COPY libs/data_utils/pyproject.toml libs/data_utils/README.md libs/data_utils/\n"
    ) in dockerfile
    assert "uv sync --package data-utils --no-dev --locked --no-editable\n" in dockerfile
    assert "COPY libs/data_utils/src libs/data_utils/src\n" in dockerfile
    assert dockerfile.endswith('CMD ["python", "-m", "data_utils"]\n')
    compile(files["src/data_utils/__main__.py"], "__main__.py", "exec")


def test_image_layer_without_a_known_uv() -> None:
    """Without a known uv version, the image takes the latest uv."""
    # GIVEN an unknown uv version

    # WHEN rendering the image layer
    dockerfile = _member(enums.TemplateKind.MEMBER_IMAGE, deploy="image", uv_version="")[
        "Dockerfile"
    ]

    # THEN the latest uv image is used
    assert "COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv\n" in dockerfile


@pytest.mark.parametrize("layer", [enums.TemplateKind.MEMBER, enums.TemplateKind.MEMBER_IMAGE])
def test_member_layers_use_only_documented_variables(layer: enums.TemplateKind) -> None:
    """Mothership's own member layers use only the documented variables."""
    # GIVEN one of mothership's own member layers: `layer`
    renderer = jinja_renderer.JinjaTemplateRenderer()

    # WHEN listing the variables it uses
    used = renderer.variables(layer)

    # THEN they are all documented
    assert used <= constants.MEMBER_VARIABLES


def test_member_base_asks_for_a_description() -> None:
    """Mothership's own base uses the description, so `new` asks for it."""
    # GIVEN mothership's own member base
    renderer = jinja_renderer.JinjaTemplateRenderer()

    # WHEN listing the variables it uses
    used = renderer.variables(enums.TemplateKind.MEMBER)

    # THEN the description is among them
    assert "description" in used


def test_a_template_directory_on_disk(tmp_path: pathlib.Path) -> None:
    """A directory template renders `.jinja` files and paths, copies the rest, skips leftovers."""
    # GIVEN a template with a templated path, a plain file with braces, and editor leftovers
    (tmp_path / "src" / "{{ module }}").mkdir(parents=True)
    (tmp_path / "src" / "{{ module }}" / "__init__.py.jinja").write_text('"""{{ name }}."""\n')
    (tmp_path / "ci.yml").write_text("token: ${{ github.token }}\n")
    (tmp_path / ".DS_Store").write_bytes(b"\x00\x87")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "x.pyc").write_bytes(b"\x00\x87")
    renderer = jinja_renderer.JinjaTemplateRenderer()

    # WHEN listing its variables and rendering it
    used = renderer.variables(tmp_path)
    rendered = renderer.render(tmp_path, {"module": "engine", "name": "engine"})

    # THEN only the path and the .jinja file count, and the plain file is copied as it is
    assert used == {"module", "name"}
    assert rendered == [
        planned_file.PlannedFile(pathlib.PurePosixPath("ci.yml"), "token: ${{ github.token }}\n"),
        planned_file.PlannedFile(
            pathlib.PurePosixPath("src/engine/__init__.py"), '"""engine."""\n'
        ),
    ]


def test_bad_jinja_is_reported_with_file_and_line(tmp_path: pathlib.Path) -> None:
    """A Jinja syntax error names the template file and line."""
    # GIVEN a template file with an unclosed tag on line 2
    (tmp_path / "README.md.jinja").write_text("# {{ name }}\n{% if description %}\n")
    renderer = jinja_renderer.JinjaTemplateRenderer()

    # WHEN listing its variables
    with pytest.raises(exceptions.TemplateError) as exc:
        renderer.variables(tmp_path)

    # THEN the error names the file and line
    assert str(exc.value).startswith("template README.md.jinja, line 2: ")


def test_a_failing_render_names_the_file(tmp_path: pathlib.Path) -> None:
    """A template that fails while rendering names its file."""
    # GIVEN a template using an attribute the value does not have
    (tmp_path / "x.jinja").write_text("{{ name.serial_number }}\n")
    renderer = jinja_renderer.JinjaTemplateRenderer()

    # WHEN rendering it
    with pytest.raises(exceptions.TemplateError) as exc:
        renderer.render(tmp_path, {"name": "ash"})

    # THEN the error names the file
    assert str(exc.value).startswith("template x.jinja: ")
    assert "serial_number" in str(exc.value)


def test_a_binary_file_is_refused(tmp_path: pathlib.Path) -> None:
    """A file that is not UTF-8 text is refused, naming it."""
    # GIVEN a template with a binary file
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x87")
    renderer = jinja_renderer.JinjaTemplateRenderer()

    # WHEN rendering it
    with pytest.raises(exceptions.TemplateError) as exc:
        renderer.render(tmp_path, {})

    # THEN the error names the file
    assert "template file logo.png is not UTF-8 text" in str(exc.value)
