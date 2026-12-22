"""Tests for `mothership.application.use_cases.init_workspace`, against in-memory fakes."""

import pathlib
from collections.abc import Mapping

import pytest

from mothership.application import results
from mothership.application.use_cases import init_workspace
from mothership.domain import enums, exceptions, models
from mothership.domain.models import planned_file, values, workspace_spec

pytestmark = pytest.mark.unit

ROOT = pathlib.Path("/lv-426")
SPEC = workspace_spec.WorkspaceSpec(name=values.ProjectName("hadleys-hope"))


class FakeFileSystem:
    """In-memory `IFileSystem`: remembers what was written."""

    def __init__(self, existing: set[pathlib.Path] | None = None) -> None:
        """Start with `existing` paths already present."""
        self.existing = existing or set()
        self.written: dict[pathlib.Path, str] = {}

    def exists(self, path: pathlib.Path) -> bool:
        """Report a path as present if it existed or was written."""
        return path in self.existing or path in self.written

    def write_text(self, path: pathlib.Path, content: str) -> None:
        """Remember the written content instead of touching the disk."""
        self.written[path] = content


class FakeRenderer:
    """`ITemplateRenderer` that renders one pyproject.toml and records each call."""

    def __init__(self) -> None:
        """Start without calls."""
        self.calls: list[tuple[enums.TemplateKind, dict[str, object]]] = []

    def variables(self, template: enums.TemplateKind | pathlib.Path) -> frozenset[str]:
        """Not used by init: the workspace template is mothership's own."""
        raise NotImplementedError(template)

    def render(
        self, template: enums.TemplateKind | pathlib.Path, context: Mapping[str, object]
    ) -> list[planned_file.PlannedFile]:
        """Record the call and return a single rendered file."""
        assert isinstance(template, enums.TemplateKind)
        self.calls.append((template, dict(context)))
        return [
            planned_file.PlannedFile(
                pathlib.PurePosixPath("pyproject.toml"), f"name = {context['name']}"
            )
        ]


class FakeVersionControl:
    """`IVersionControl` with a chosen outcome; `result=None` plays a machine without git."""

    def __init__(
        self, *, repository: bool = False, result: results.CommandResult | None = None
    ) -> None:
        """Choose whether the target is a repository and what `init` returns."""
        self.repository = repository
        self.result = result
        self.initialised: list[pathlib.Path] = []

    def is_repository(self, path: pathlib.Path) -> bool:  # noqa: ARG002 - port signature
        """Return the chosen answer for every path."""
        return self.repository

    def init(self, path: pathlib.Path) -> results.CommandResult:
        """Return the chosen result, or raise as if git were missing."""
        if self.result is None:
            raise exceptions.ToolNotFoundError("git")
        self.initialised.append(path)
        return self.result

    def author(self, path: pathlib.Path) -> models.Author | None:
        """Not used by init: the root has no authors."""
        raise NotImplementedError(path)

    def repository_url(self, path: pathlib.Path) -> models.RepositoryUrl | None:
        """Not used by init."""
        raise NotImplementedError(path)


class FakePackageManager:
    """`IPackageManager` with a chosen outcome; `result=None` plays a machine without uv."""

    def __init__(
        self, *, result: results.CommandResult | None = None, version: str | None = "0.13.15"
    ) -> None:
        """Choose what `sync` returns and which version is reported."""
        self.result = result
        self._version = version
        self.synced: list[pathlib.Path] = []

    def version(self) -> str | None:
        """Return the chosen version."""
        return self._version

    def sync(self, path: pathlib.Path) -> results.CommandResult:
        """Return the chosen result, or raise as if uv were missing."""
        if self.result is None:
            raise exceptions.ToolNotFoundError("uv")
        self.synced.append(path)
        return self.result


def _use_case(
    file_system: FakeFileSystem | None = None,
    renderer: FakeRenderer | None = None,
    version_control: FakeVersionControl | None = None,
    package_manager: FakePackageManager | None = None,
) -> init_workspace.InitWorkspaceUseCase:
    """Build the use case with fakes; every step succeeds unless a fake says otherwise."""
    return init_workspace.InitWorkspaceUseCase(
        file_system=file_system or FakeFileSystem(),
        renderer=renderer or FakeRenderer(),
        version_control=version_control or FakeVersionControl(result=results.CommandResult(0)),
        package_manager=package_manager or FakePackageManager(result=results.CommandResult(0)),
        mothership_version="9.9.9",
    )


def test_plan_renders_the_workspace_templates_with_tool_versions() -> None:
    """Planning renders the workspace templates with the user's choices and tool versions."""
    # GIVEN a renderer that records what it is asked
    renderer = FakeRenderer()
    use_case = _use_case(renderer=renderer)

    # WHEN planning the workspace
    plan = use_case.plan(ROOT, SPEC)

    # THEN it rendered the workspace templates with the choices and tool versions
    [(kind, context)] = renderer.calls
    assert kind is enums.TemplateKind.WORKSPACE
    assert context["name"] == "hadleys-hope"
    assert context["uv_version"] == "0.13.15"
    assert context["mothership_version"] == "9.9.9"
    assert context["scope_variable"] == "RELEASE"
    assert pathlib.PurePosixPath("apps/.gitkeep") in plan.paths


def test_plan_touches_nothing() -> None:
    """Planning never writes a file."""
    # GIVEN an empty file system
    file_system = FakeFileSystem()
    use_case = _use_case(file_system=file_system)

    # WHEN planning the workspace
    use_case.plan(ROOT, SPEC)

    # THEN nothing was written
    assert file_system.written == {}


def test_plan_refuses_existing_files() -> None:
    """Planning stops when a file it would create already exists."""
    # GIVEN a target where pyproject.toml already exists
    file_system = FakeFileSystem(existing={ROOT / "pyproject.toml"})
    use_case = _use_case(file_system=file_system)

    # WHEN planning the workspace
    with pytest.raises(exceptions.FileConflictError) as exc:
        use_case.plan(ROOT, SPEC)

    # THEN the error names the existing file
    assert exc.value.paths == (pathlib.PurePosixPath("pyproject.toml"),)


def test_execute_writes_every_file_then_runs_the_steps() -> None:
    """Executing writes every planned file, then runs `git init` and `uv sync`."""
    # GIVEN a plan, with git and uv that both succeed
    file_system = FakeFileSystem()
    version_control = FakeVersionControl(result=results.CommandResult(0))
    package_manager = FakePackageManager(result=results.CommandResult(0))
    use_case = _use_case(
        file_system, version_control=version_control, package_manager=package_manager
    )
    plan = use_case.plan(ROOT, SPEC)

    # WHEN carrying out the plan
    result = use_case.execute(plan, init_git=True, sync=True)

    # THEN every file is written and both steps ran
    assert file_system.written[ROOT / "pyproject.toml"] == "name = hadleys-hope"
    assert set(file_system.written) == {ROOT / path for path in result.plan.paths}
    assert result.git == results.StepResult(enums.StepStatus.DONE)
    assert result.sync == results.StepResult(enums.StepStatus.DONE)
    assert version_control.initialised == [ROOT]
    assert package_manager.synced == [ROOT]


def test_execute_refuses_files_that_appeared_after_planning() -> None:
    """Executing checks again and writes nothing if files appeared since planning."""
    # GIVEN files that appeared between planning and executing
    file_system = FakeFileSystem()
    use_case = _use_case(file_system)
    plan = use_case.plan(ROOT, SPEC)
    file_system.existing.add(ROOT / "README.md")
    file_system.existing.add(ROOT / "pyproject.toml")

    # WHEN carrying out the plan
    with pytest.raises(exceptions.FileConflictError):
        use_case.execute(plan, init_git=False, sync=False)

    # THEN nothing was written
    assert file_system.written == {}


def test_skipped_steps_do_not_run() -> None:
    """Steps the user skipped are reported as skipped and never run."""
    # GIVEN a plan, with git and uv available
    version_control = FakeVersionControl(result=results.CommandResult(0))
    package_manager = FakePackageManager(result=results.CommandResult(0))
    use_case = _use_case(version_control=version_control, package_manager=package_manager)
    plan = use_case.plan(ROOT, SPEC)

    # WHEN carrying it out without git and without sync
    result = use_case.execute(plan, init_git=False, sync=False)

    # THEN both steps are skipped and neither tool ran
    assert result.git.status is enums.StepStatus.SKIPPED
    assert result.sync.status is enums.StepStatus.SKIPPED
    assert version_control.initialised == []
    assert package_manager.synced == []


@pytest.mark.parametrize(
    ("version_control", "expected"),
    [
        (
            FakeVersionControl(repository=True, result=results.CommandResult(0)),
            results.StepResult(enums.StepStatus.NOT_NEEDED),
        ),
        (FakeVersionControl(result=None), results.StepResult(enums.StepStatus.TOOL_MISSING)),
        (
            FakeVersionControl(result=results.CommandResult(128, stderr=" denied \n")),
            results.StepResult(enums.StepStatus.FAILED, "denied"),
        ),
    ],
)
def test_git_outcomes(version_control: FakeVersionControl, expected: results.StepResult) -> None:
    """`git init` is not needed in a repository; a missing or failing git is a result."""
    # GIVEN git in some state: `version_control`
    use_case = _use_case(version_control=version_control)
    plan = use_case.plan(ROOT, SPEC)

    # WHEN carrying out the plan with git
    result = use_case.execute(plan, init_git=True, sync=False)

    # THEN the git step reports that state
    assert result.git == expected


@pytest.mark.parametrize(
    ("package_manager", "expected"),
    [
        (
            FakePackageManager(result=None, version=None),
            results.StepResult(enums.StepStatus.TOOL_MISSING),
        ),
        (
            FakePackageManager(result=results.CommandResult(2, stderr="offline")),
            results.StepResult(enums.StepStatus.FAILED, "offline"),
        ),
    ],
)
def test_sync_outcomes(package_manager: FakePackageManager, expected: results.StepResult) -> None:
    """A missing or failing uv is reported as a result, with uv's own error output."""
    # GIVEN uv in some state: `package_manager`
    use_case = _use_case(package_manager=package_manager)
    plan = use_case.plan(ROOT, SPEC)

    # WHEN carrying out the plan with sync
    result = use_case.execute(plan, init_git=False, sync=True)

    # THEN the sync step reports that state
    assert result.sync == expected
