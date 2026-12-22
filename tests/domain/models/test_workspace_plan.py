"""Tests for `mothership.domain.models.workspace_plan`."""

import pathlib

import pytest

from mothership.domain.models import planned_file, values, workspace_plan, workspace_spec

pytestmark = pytest.mark.unit


def test_plan_adds_a_gitkeep_per_group_and_sorts() -> None:
    """Every group gets a `.gitkeep`, and all files are sorted by path."""
    # GIVEN two groups and two rendered files, out of order
    spec = workspace_spec.WorkspaceSpec(
        name=values.ProjectName("x"), groups=values.GroupNames(("libs", "apps"))
    )
    rendered = [
        planned_file.PlannedFile(pathlib.PurePosixPath("pyproject.toml"), "toml"),
        planned_file.PlannedFile(pathlib.PurePosixPath(".gitignore")),
    ]

    # WHEN planning the workspace
    plan = workspace_plan.WorkspacePlan.build(pathlib.Path("/ship"), spec, rendered)

    # THEN each group has a .gitkeep and every path is sorted
    assert plan.paths == (
        pathlib.PurePosixPath(".gitignore"),
        pathlib.PurePosixPath("apps/.gitkeep"),
        pathlib.PurePosixPath("libs/.gitkeep"),
        pathlib.PurePosixPath("pyproject.toml"),
    )


def test_target_is_under_the_root() -> None:
    """A planned file is written below the plan's root directory."""
    # GIVEN a plan rooted at /ship
    spec = workspace_spec.WorkspaceSpec(name=values.ProjectName("x"))
    planned = planned_file.PlannedFile(pathlib.PurePosixPath("pyproject.toml"))
    plan = workspace_plan.WorkspacePlan.build(pathlib.Path("/ship"), spec, [planned])

    # WHEN asking where a file goes
    target = plan.target(planned)

    # THEN it lands inside /ship
    assert target == pathlib.Path("/ship/pyproject.toml")
