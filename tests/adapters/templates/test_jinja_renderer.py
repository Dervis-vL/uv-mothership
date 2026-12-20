"""Tests for `mothership.adapters.templates.jinja_renderer`, with the bundled templates."""

import pathlib
import tomllib

import pytest

from mothership.adapters.templates import jinja_renderer
from mothership.domain import enums
from mothership.domain.models import scaffold_plan, values, workspace_spec

pytestmark = pytest.mark.unit


def _workspace(spec: workspace_spec.WorkspaceSpec, uv_version: str | None = None) -> dict[str, str]:
    """Render the bundled workspace templates for `spec`, keyed by output path."""
    context = {**spec.template_context(), "uv_version": uv_version, "mothership_version": "0.2.0"}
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
        groups=values.MemberGroups(("libs", "services")),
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
        groups=values.MemberGroups(("apps", "libs", "services")),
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
        name=values.ProjectName("x"), groups=values.MemberGroups(("a_very_long_group_name",))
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
        scaffold_plan.PlannedFile(pathlib.PurePosixPath(".env"), "A=1\n"),
        scaffold_plan.PlannedFile(pathlib.PurePosixPath("sulaco/__init__.py"), 'NAME = "sulaco"\n'),
    ]
