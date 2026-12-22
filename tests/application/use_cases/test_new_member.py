"""Tests for `mothership.application.use_cases.new_member`, against in-memory fakes."""

import pathlib
from collections.abc import Mapping

import pytest

from mothership.application import results
from mothership.application.use_cases import new_member
from mothership.domain import enums, exceptions, models

pytestmark = pytest.mark.unit

ROOT = pathlib.Path("/nostromo")
WEB = models.Member(models.ProjectName("web"), pathlib.PurePosixPath("apps/web"))
NOSTROMO = models.Workspace(root=ROOT, patterns=("apps/*", "libs/*"), members=(WEB,))
OWN = models.MemberTemplate((enums.TemplateKind.MEMBER,), frozenset({"name"}))
TEMPLATES = ROOT / "templates"
CUSTOM_DIR = TEMPLATES / "member"
NONE = enums.DeployKind.NONE


def _spec(
    raw: str = "libs/data-utils", *dependents: models.Member, deploy: str = "none"
) -> models.MemberSpec:
    """Build the spec of a new member, with optional dependents and deploy kinds."""
    return models.MemberSpec(
        path=models.MemberPath.parse(raw),
        deploy=enums.DeployKind.parse(deploy),
        dependents=dependents,
    )


class FakeWorkspaces:
    """In-memory `IWorkspaceRepository`: one workspace, and a record of the edits."""

    def __init__(self, workspace: models.Workspace = NOSTROMO) -> None:
        """Hold the workspace that every directory belongs to."""
        self.workspace = workspace
        self.searched: list[pathlib.Path] = []
        self.groups: list[str] = []
        self.dependencies: list[tuple[models.Member, models.ProjectName]] = []
        self.deploys: list[tuple[pathlib.PurePosixPath, enums.DeployKind]] = []

    def find_root(self, start: pathlib.Path) -> pathlib.Path:
        """Record the search and return the workspace's root."""
        self.searched.append(start)
        return self.workspace.root

    def get(self, root: pathlib.Path) -> models.Workspace:
        """Return the workspace, which must be the one at `root`."""
        assert root == self.workspace.root
        return self.workspace

    def add_group(self, workspace: models.Workspace, group: str) -> None:
        """Record the group added to the workspace."""
        assert workspace is self.workspace
        self.groups.append(group)

    def record_deploy(
        self, workspace: models.Workspace, path: pathlib.PurePosixPath, deploy: enums.DeployKind
    ) -> None:
        """Record the deploy kinds recorded for a member."""
        assert workspace is self.workspace
        self.deploys.append((path, deploy))

    def add_dependency(
        self, workspace: models.Workspace, member: models.Member, dependency: models.ProjectName
    ) -> None:
        """Record the dependency added to a member."""
        assert workspace is self.workspace
        self.dependencies.append((member, dependency))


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
    """`ITemplateRenderer` with chosen variables per layer, recording each render.

    Every layer renders a `pyproject.toml` and a file named after the layer; mothership's
    own base also has a changelog, a project's base not.
    """

    def __init__(self, variables: Mapping[str, frozenset[str]] | None = None) -> None:
        """Choose the variables of each layer, by layer name; others use only `name`."""
        self._variables = variables or {}
        self.rendered: list[tuple[models.Layer, dict[str, object]]] = []

    @staticmethod
    def _name(layer: models.Layer) -> str:
        """Return a layer's name: its bundled kind or its directory name."""
        return layer.value if isinstance(layer, enums.TemplateKind) else layer.name

    def variables(self, template: models.Layer) -> frozenset[str]:
        """Return the chosen variables of a layer."""
        return self._variables.get(self._name(template), frozenset({"name"}))

    def render(
        self, template: models.Layer, context: Mapping[str, object]
    ) -> list[models.PlannedFile]:
        """Record the call and return the layer's files."""
        self.rendered.append((template, dict(context)))
        name = self._name(template)
        deploy = context["deploy"]
        pyproject = models.PlannedFile(
            pathlib.PurePosixPath("pyproject.toml"),
            f'[project]\nname = "{context["name"]}"\n[tool.mothership]\ndeploy = {deploy}\n',
        )
        files = [pyproject, models.PlannedFile(pathlib.PurePosixPath("layer.txt"), name)]
        if template is enums.TemplateKind.MEMBER:
            files.append(models.PlannedFile(pathlib.PurePosixPath("CHANGELOG.md"), "own"))
        return files


class FakeVersionControl:
    """`IVersionControl` that knows one author."""

    def is_repository(self, path: pathlib.Path) -> bool:
        """Not used by new."""
        raise NotImplementedError(path)

    def init(self, path: pathlib.Path) -> results.CommandResult:
        """Not used by new."""
        raise NotImplementedError(path)

    def author(self, path: pathlib.Path) -> models.Author | None:
        """Return Ripley for the workspace root."""
        assert path == ROOT
        return models.Author("Ellen Ripley", "ripley@nostromo.test")

    def repository_url(self, path: pathlib.Path) -> models.RepositoryUrl | None:
        """Return the nostromo repository for the workspace root."""
        assert path == ROOT
        return models.RepositoryUrl("https://github.com/weyland/nostromo")


class FakePackageManager:
    """`IPackageManager` with a chosen sync outcome; `result=None` plays a machine without uv."""

    def __init__(self, result: results.CommandResult | None = None) -> None:
        """Choose what `sync` returns."""
        self.result = result
        self.synced: list[pathlib.Path] = []

    def version(self) -> str | None:
        """Return a fixed uv version."""
        return "0.13.15"

    def sync(self, path: pathlib.Path) -> results.CommandResult:
        """Return the chosen result, or raise as if uv were missing."""
        if self.result is None:
            raise exceptions.ToolNotFoundError("uv")
        self.synced.append(path)
        return self.result


def _use_case(
    *,
    workspaces: FakeWorkspaces | None = None,
    file_system: FakeFileSystem | None = None,
    renderer: FakeRenderer | None = None,
    package_manager: FakePackageManager | None = None,
) -> new_member.NewMemberUseCase:
    """Build the use case with fakes; every step succeeds unless a fake says otherwise."""
    return new_member.NewMemberUseCase(
        workspaces=workspaces or FakeWorkspaces(),
        file_system=file_system or FakeFileSystem(),
        renderer=renderer or FakeRenderer(),
        version_control=FakeVersionControl(),
        package_manager=package_manager or FakePackageManager(results.CommandResult(0)),
    )


def test_workspace_is_found_from_a_directory_inside_it() -> None:
    """The workspace is found from any directory and read from its root."""
    # GIVEN a repository that places every directory in the nostromo workspace
    workspaces = FakeWorkspaces()
    use_case = _use_case(workspaces=workspaces)

    # WHEN asking for the workspace of a member's directory
    found = use_case.workspace(ROOT / "apps" / "web")

    # THEN the search started there and the workspace came back
    assert workspaces.searched == [ROOT / "apps" / "web"]
    assert found is NOSTROMO


@pytest.mark.parametrize(
    ("workspace", "given", "existing", "deploy", "expected"),
    [
        (
            NOSTROMO,
            None,
            set(),
            "wheel, image",
            (enums.TemplateKind.MEMBER, enums.TemplateKind.MEMBER_IMAGE),
        ),
        (
            models.Workspace(root=ROOT, templates=pathlib.PurePosixPath("templates")),
            None,
            {TEMPLATES, CUSTOM_DIR},
            "image",
            (CUSTOM_DIR, enums.TemplateKind.MEMBER_IMAGE),
        ),
        (
            models.Workspace(root=ROOT, templates=pathlib.PurePosixPath("elsewhere")),
            TEMPLATES,
            {TEMPLATES, TEMPLATES / "member-image", TEMPLATES / "member-bundle"},
            "image, bundle",
            (enums.TemplateKind.MEMBER, TEMPLATES / "member-image", TEMPLATES / "member-bundle"),
        ),
    ],
    ids=["own", "configured-base", "given-wins-per-layer"],
)
def test_template_layers_come_from_the_project_else_mothership(
    workspace: models.Workspace,
    given: pathlib.Path | None,
    existing: set[pathlib.Path],
    deploy: str,
    expected: tuple[models.Layer, ...],
) -> None:
    """Each layer is the project's if it has it, else mothership's; kinds without one add none."""
    # GIVEN a workspace config, a flag, the project's layers and deploy kinds: the parameters
    use_case = _use_case(file_system=FakeFileSystem(existing=existing))

    # WHEN choosing the template
    template = use_case.template(workspace, given, enums.DeployKind.parse(deploy))

    # THEN the layers are base first, then one per deploy kind that has one
    assert template == models.MemberTemplate(expected, frozenset({"name"}))


def test_template_variables_are_those_of_every_layer() -> None:
    """The template uses the variables of all its layers together."""
    # GIVEN a base using the description and an image layer using the members
    renderer = FakeRenderer(
        {
            "member": frozenset({"name", "description"}),
            "member-image": frozenset({"members"}),
        }
    )
    use_case = _use_case(renderer=renderer)

    # WHEN choosing the template of an image member
    template = use_case.template(NOSTROMO, None, enums.DeployKind.parse("image"))

    # THEN the variables of both layers count
    assert template.variables == {"name", "description", "members"}


def test_templates_directory_must_exist() -> None:
    """A templates directory that does not exist is an error naming it."""
    # GIVEN a templates directory that is not there
    use_case = _use_case()

    # WHEN choosing it
    with pytest.raises(exceptions.TemplateError) as exc:
        use_case.template(NOSTROMO, TEMPLATES, NONE)

    # THEN the error names the directory
    assert str(exc.value) == f"member templates directory not found: {TEMPLATES}"


def test_template_with_unknown_variables_is_refused() -> None:
    """A template using variables mothership does not know is refused, listing them."""
    # GIVEN a template that uses two unknown variables
    renderer = FakeRenderer({"member": frozenset({"name", "team", "cost_centre"})})
    use_case = _use_case(renderer=renderer)

    # WHEN checking it
    with pytest.raises(exceptions.TemplateError) as exc:
        use_case.template(NOSTROMO, None, NONE)

    # THEN the error lists the unknown and the known variables
    assert "uses unknown variables: cost_centre, team; known: author_email" in str(exc.value)


def test_plan_renders_motherships_template_with_the_derived_values() -> None:
    """With mothership's own template, it is rendered once with the user's and derived values."""
    # GIVEN mothership's own template
    renderer = FakeRenderer()
    use_case = _use_case(renderer=renderer)

    # WHEN planning a member
    plan = use_case.plan(NOSTROMO, OWN, _spec())

    # THEN the template got the name, the author and the uv build backend
    [(template, context)] = renderer.rendered
    assert template is enums.TemplateKind.MEMBER
    assert context["name"] == "data-utils"
    assert context["author_name"] == "Ellen Ripley"
    assert context["build_backend"] == "uv_build>=0.13.15,<0.14"
    assert context["repository_url"] == "https://github.com/weyland/nostromo"
    assert [str(path) for path in plan.paths] == [
        "libs/data_utils/CHANGELOG.md",
        "libs/data_utils/layer.txt",
        "libs/data_utils/pyproject.toml",
    ]


def test_plan_layers_a_custom_base_and_adds_mothership_release_files() -> None:
    """Later layers replace earlier files, and mothership's changelog fills the gap."""
    # GIVEN a project base without a changelog, and mothership's image layer
    renderer = FakeRenderer()
    use_case = _use_case(renderer=renderer)
    template = models.MemberTemplate(
        (CUSTOM_DIR, enums.TemplateKind.MEMBER_IMAGE), frozenset({"name"})
    )

    # WHEN planning an image member with it
    plan = use_case.plan(NOSTROMO, template, _spec(deploy="image"))

    # THEN both layers and the fallback were rendered, the image layer's file won
    assert [layer for layer, _ in renderer.rendered] == [
        CUSTOM_DIR,
        enums.TemplateKind.MEMBER_IMAGE,
        enums.TemplateKind.MEMBER,
    ]
    files = {str(planned.path): planned.content for planned in plan.files}
    assert files["layer.txt"] == "member-image"
    assert files["CHANGELOG.md"] == "own"


def test_plan_checks_the_name_again() -> None:
    """Planning refuses a name that is already a member, even if the caller did not check."""
    # GIVEN a spec for a member called web
    use_case = _use_case()

    # WHEN planning it
    with pytest.raises(exceptions.InvalidValueError) as exc:
        use_case.plan(NOSTROMO, OWN, _spec("libs/web"))

    # THEN it is refused
    assert "a member named 'web' already exists" in str(exc.value)


def test_plan_refuses_existing_files() -> None:
    """Planning stops when a file it would create already exists, naming it from the root."""
    # GIVEN a member directory that already has a pyproject.toml
    file_system = FakeFileSystem(existing={ROOT / "libs/data_utils/pyproject.toml"})
    use_case = _use_case(file_system=file_system)

    # WHEN planning the member
    with pytest.raises(exceptions.FileConflictError) as exc:
        use_case.plan(NOSTROMO, OWN, _spec())

    # THEN the error names the file relative to the workspace root
    assert exc.value.paths == (pathlib.PurePosixPath("libs/data_utils/pyproject.toml"),)


def test_execute_writes_the_member_wires_the_dependents_and_syncs() -> None:
    """Executing writes every file, adds the dependency to each dependent, then syncs."""
    # GIVEN a plan for a member in a covered group, with web depending on it
    workspaces = FakeWorkspaces()
    file_system = FakeFileSystem()
    package_manager = FakePackageManager(results.CommandResult(0))
    use_case = _use_case(
        workspaces=workspaces, file_system=file_system, package_manager=package_manager
    )
    plan = use_case.plan(NOSTROMO, OWN, _spec("libs/data-utils", WEB, deploy="wheel"))

    # WHEN carrying out the plan
    result = use_case.execute(plan, sync=True)

    # THEN the files are written, web depends on it, the group is untouched, and it synced
    assert set(file_system.written) == {ROOT / path for path in plan.paths}
    assert workspaces.deploys == [
        (pathlib.PurePosixPath("libs/data_utils"), enums.DeployKind.parse("wheel"))
    ]
    assert workspaces.dependencies == [(WEB, models.ProjectName("data-utils"))]
    assert workspaces.groups == []
    assert result.sync == results.StepResult(enums.StepStatus.DONE)
    assert package_manager.synced == [ROOT]


def test_execute_adds_a_new_group_to_the_workspace() -> None:
    """A member in a group no members glob covers gets its group added."""
    # GIVEN a plan for a member in a new group
    workspaces = FakeWorkspaces()
    use_case = _use_case(workspaces=workspaces)
    plan = use_case.plan(NOSTROMO, OWN, _spec("tools/codegen"))

    # WHEN carrying out the plan
    use_case.execute(plan, sync=False)

    # THEN the group was added
    assert workspaces.groups == ["tools"]


def test_execute_refuses_files_that_appeared_after_planning() -> None:
    """Executing checks again, and writes and edits nothing if files appeared since planning."""
    # GIVEN a file that appeared between planning and executing
    workspaces = FakeWorkspaces()
    file_system = FakeFileSystem()
    use_case = _use_case(workspaces=workspaces, file_system=file_system)
    plan = use_case.plan(NOSTROMO, OWN, _spec("tools/codegen", WEB))
    file_system.existing.add(ROOT / "tools/codegen/CHANGELOG.md")

    # WHEN carrying out the plan
    with pytest.raises(exceptions.FileConflictError):
        use_case.execute(plan, sync=False)

    # THEN nothing was written or edited
    assert file_system.written == {}
    assert (workspaces.groups, workspaces.dependencies, workspaces.deploys) == ([], [], [])


@pytest.mark.parametrize(
    ("package_manager", "sync", "expected"),
    [
        (FakePackageManager(results.CommandResult(0)), False, enums.StepStatus.SKIPPED),
        (
            FakePackageManager(results.CommandResult(2, stderr="offline")),
            True,
            enums.StepStatus.FAILED,
        ),
        (FakePackageManager(None), True, enums.StepStatus.TOOL_MISSING),
    ],
    ids=["skipped", "failed", "missing"],
)
def test_sync_outcomes(
    package_manager: FakePackageManager, sync: bool, expected: enums.StepStatus
) -> None:
    """A skipped, failing or missing `uv sync` is reported as a result, not raised."""
    # GIVEN uv in some state, and sync asked for or not: `package_manager`, `sync`
    use_case = _use_case(package_manager=package_manager)
    plan = use_case.plan(NOSTROMO, OWN, _spec())

    # WHEN carrying out the plan
    result = use_case.execute(plan, sync=sync)

    # THEN the sync step reports that state
    assert result.sync.status is expected
