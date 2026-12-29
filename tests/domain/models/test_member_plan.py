"""Tests for `mothership.domain.models.member_plan`."""

import pathlib

import pytest

from mothership.domain import enums, exceptions
from mothership.domain.models import member_plan, member_spec, planned_file, values, workspace

pytestmark = pytest.mark.unit

NOSTROMO = workspace.Workspace(root=pathlib.Path("/nostromo"), patterns=("libs/*",))
SPEC = member_spec.MemberSpec(path=values.MemberPath.parse("libs/data-utils"))
PYPROJECT = planned_file.PlannedFile(
    pathlib.PurePosixPath("pyproject.toml"), '[project]\nname = "data-utils"\n'
)


def _file(path: str, content: str = "") -> planned_file.PlannedFile:
    """Build a planned file at a relative path."""
    return planned_file.PlannedFile(pathlib.PurePosixPath(path), content)


def test_build_sorts_and_places_the_files() -> None:
    """The plan sorts the files and places them in the member's directory."""
    # GIVEN rendered files, out of order
    rendered = [PYPROJECT, _file("CHANGELOG.md"), _file("src/data_utils/__init__.py")]

    # WHEN building the plan
    plan = member_plan.MemberPlan.build(NOSTROMO, SPEC, rendered)

    # THEN the files are sorted and placed under libs/data_utils
    assert [str(path) for path in plan.paths] == [
        "libs/data_utils/CHANGELOG.md",
        "libs/data_utils/pyproject.toml",
        "libs/data_utils/src/data_utils/__init__.py",
    ]
    assert plan.directory == pathlib.Path("/nostromo/libs/data_utils")
    assert plan.target(PYPROJECT) == pathlib.Path("/nostromo/libs/data_utils/pyproject.toml")
    assert plan.new_group is False


def test_build_adds_only_the_missing_release_files_from_the_fallback() -> None:
    """The fallback fills in a missing changelog or scope file, and nothing else."""
    # GIVEN a template with its own changelog but no scope file
    rendered = [PYPROJECT, _file("CHANGELOG.md", "mine")]
    fallback = [
        _file("CHANGELOG.md", "own"),
        _file("release_scope.env", "RELEASE=minor"),
        _file("README.md"),
    ]

    # WHEN building the plan with mothership's files as the fallback
    plan = member_plan.MemberPlan.build(NOSTROMO, SPEC, rendered, fallback)

    # THEN the scope file is added and the template's changelog kept
    assert {str(planned.path): planned.content for planned in plan.files} == {
        "CHANGELOG.md": "mine",
        "pyproject.toml": PYPROJECT.content,
        "release_scope.env": "RELEASE=minor",
    }


def test_build_marks_a_group_the_workspace_does_not_cover() -> None:
    """A member outside every members glob needs its group added to the workspace."""
    # GIVEN a member in a group the workspace does not cover
    spec = member_spec.MemberSpec(path=values.MemberPath.parse("tools/data-utils"))

    # WHEN building the plan
    plan = member_plan.MemberPlan.build(NOSTROMO, spec, [PYPROJECT])

    # THEN the plan adds the group
    assert plan.new_group is True


@pytest.mark.parametrize(
    ("rendered", "message"),
    [
        ([], "has no pyproject.toml"),
        ([_file("pyproject.toml", "[project\n")], "is not valid TOML"),
        ([_file("pyproject.toml", '[project]\nname = "foo"\n')], "found 'foo'"),
        ([_file("pyproject.toml", "[tool.x]\n")], "found None"),
        ([_file("pyproject.toml", "project = 1\n")], "found None"),
        ([_file("pyproject.toml", "[project]\nname = 3\n")], "found 3"),
        ([_file("pyproject.toml", '[project]\nname = "!!"\n')], "found '!!'"),
    ],
    ids=[
        "missing",
        "invalid",
        "other-name",
        "no-project",
        "project-not-a-table",
        "not-text",
        "bad",
    ],
)
def test_build_refuses_a_template_without_this_members_pyproject(
    rendered: list[planned_file.PlannedFile], message: str
) -> None:
    """The template must make a valid `pyproject.toml` named after the member."""
    # GIVEN rendered files without a usable pyproject.toml: `rendered`

    # WHEN building the plan
    with pytest.raises(exceptions.TemplateError) as exc:
        member_plan.MemberPlan.build(NOSTROMO, SPEC, rendered)

    # THEN the error says what is wrong
    assert message in str(exc.value)


@pytest.mark.parametrize(
    ("tool", "deploy"),
    [
        ("", "none"),
        ("[tool.mothership]\ndeploy = []\n", "none"),
        ('[tool.mothership]\ndeploy = ["Image", "wheel"]\n', "wheel, image"),
        ("[tool.mothership]\n", "image"),
        ("", "image"),
    ],
    ids=["left-out-none", "empty", "same-kinds", "left-out-in-table", "left-out-image"],
)
def test_build_accepts_the_members_deploy_kinds(tool: str, deploy: str) -> None:
    """Recorded deploy kinds match in any order or case, or are left out for mothership."""
    # GIVEN a pyproject.toml recording `tool` for a member deployed as `deploy`
    spec = member_spec.MemberSpec(path=SPEC.path, deploy=enums.DeployKind.parse(deploy))
    rendered = [_file("pyproject.toml", PYPROJECT.content + tool)]

    # WHEN building the plan
    plan = member_plan.MemberPlan.build(NOSTROMO, spec, rendered)

    # THEN it is accepted
    assert plan.spec.deploy == spec.deploy


@pytest.mark.parametrize(
    "tool",
    [
        '[tool.mothership]\ndeploy = ["wheel"]\n',
        '[tool.mothership]\ndeploy = "image"\n',
        "[tool.mothership]\ndeploy = [1]\n",
        '[tool.mothership]\ndeploy = ["lambda"]\n',
        "[tool]\nmothership = 1\n",
    ],
    ids=["other-kind", "not-a-list", "not-text", "unknown", "mothership-not-a-table"],
)
def test_build_refuses_other_deploy_kinds(tool: str) -> None:
    """For an image member, the pyproject.toml must record exactly `image`."""
    # GIVEN an image member whose pyproject.toml records `tool`
    spec = member_spec.MemberSpec(path=SPEC.path, deploy=enums.DeployKind.parse("image"))
    rendered = [_file("pyproject.toml", PYPROJECT.content + tool)]

    # WHEN building the plan
    with pytest.raises(exceptions.TemplateError) as exc:
        member_plan.MemberPlan.build(NOSTROMO, spec, rendered)

    # THEN the error says what to add
    assert "records another deploy" in str(exc.value)
    assert "than the member's (image): use deploy = {{ deploy | tojson }}" in str(exc.value)


def test_images_to_update_are_the_image_members() -> None:
    """Existing image members are the ones whose Dockerfiles need the new member."""
    # GIVEN a workspace with an image app and a wheel library
    app = workspace.Member(
        values.ProjectName("web"),
        pathlib.PurePosixPath("apps/web"),
        enums.DeployKind.parse("image"),
    )
    lib = workspace.Member(
        values.ProjectName("core"),
        pathlib.PurePosixPath("libs/core"),
        enums.DeployKind.parse("wheel"),
    )
    ship = workspace.Workspace(root=pathlib.Path("/nostromo"), members=(app, lib))
    plan = member_plan.MemberPlan.build(ship, SPEC, [PYPROJECT])

    # WHEN asking which images to update
    images = plan.images_to_update

    # THEN only the app
    assert images == (app,)
