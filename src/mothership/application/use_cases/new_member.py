"""Add a member to an existing workspace: ``mother new``."""

import pathlib

from mothership.application import ports, results
from mothership.domain import constants, enums, exceptions, models


class NewMemberUseCase:
    """Read the workspace, check the template, plan the member, then write it.

    The work is split so the driving adapter can ask its questions in between: `workspace`
    and `template` give what the questions need (the members, the variables the template
    uses), `plan` touches nothing, and `execute` writes.
    """

    def __init__(
        self,
        *,
        workspaces: ports.IWorkspaceRepository,
        file_system: ports.IFileSystem,
        renderer: ports.ITemplateRenderer,
        version_control: ports.IVersionControl,
        package_manager: ports.IPackageManager,
    ) -> None:
        """Create the use case.

        Args:
            workspaces: Reads the workspace and edits its `pyproject.toml` files.
            file_system: Where the member's files are written.
            renderer: Renders the member template.
            version_control: Knows the author to credit.
            package_manager: Reports its version and runs `uv sync`.
        """
        self._workspaces = workspaces
        self._file_system = file_system
        self._renderer = renderer
        self._version_control = version_control
        self._package_manager = package_manager

    def workspace(self, start: pathlib.Path) -> models.Workspace:
        """Read the workspace that a directory is in.

        Args:
            start: A directory in the workspace, e.g. the current one.

        Returns:
            The workspace.

        Raises:
            WorkspaceNotFoundError: If the directory is not in a uv workspace.
            ConfigError: If a `pyproject.toml` is not valid TOML.
        """
        return self._workspaces.get(self._workspaces.find_root(start))

    def template(
        self,
        workspace: models.Workspace,
        given: pathlib.Path | None,
        deploy: enums.DeployKind,
    ) -> models.MemberTemplate:
        """Choose the member template's layers and check the variables they use.

        The layers are the base, `member`, then `member-<kind>` for each deploy kind. Each
        comes from the project's templates directory if it has one, else from mothership;
        a deploy kind that neither has adds no layer.

        Args:
            workspace: The workspace, whose config may name a templates directory.
            given: A templates directory the user gave, which takes precedence.
            deploy: How the member is deployed.

        Returns:
            The template.

        Raises:
            TemplateError: If the templates directory does not exist, a file is not a
                valid template, or a layer uses a variable mothership does not know.
        """
        directory = given
        if directory is None and workspace.templates is not None:
            directory = workspace.root / workspace.templates
        if directory is not None and not self._file_system.exists(directory):
            msg = f"member templates directory not found: {directory}"
            raise exceptions.TemplateError(msg)
        names = [enums.TemplateKind.MEMBER.value, *deploy.layers]
        layers = tuple(
            layer for name in names if (layer := self._layer(directory, name)) is not None
        )
        variables = frozenset().union(*(self._renderer.variables(layer) for layer in layers))
        unknown = variables - constants.MEMBER_VARIABLES
        if unknown:
            msg = (
                f"the member template uses unknown variables: {', '.join(sorted(unknown))}; "
                f"known: {', '.join(sorted(constants.MEMBER_VARIABLES))}"
            )
            raise exceptions.TemplateError(msg)
        return models.MemberTemplate(layers, variables)

    def plan(
        self,
        workspace: models.Workspace,
        template: models.MemberTemplate,
        spec: models.MemberSpec,
    ) -> models.MemberPlan:
        """Decide every file to create and every file to edit, without touching the disk.

        Args:
            workspace: The workspace the member joins.
            template: The checked template, from `template()`.
            spec: What the user chose.

        Returns:
            The plan.

        Raises:
            InvalidValueError: If the member's name is taken or its directory excluded.
            TemplateError: If the template does not make a valid member.
            FileConflictError: If any planned file already exists.
        """
        workspace.check_new_member(spec.path)
        context = spec.template_context(
            workspace=workspace,
            author=self._version_control.author(workspace.root),
            build_backend=models.BuildBackend(self._package_manager.version()),
            repository=self._version_control.repository_url(workspace.root),
        )
        rendered: dict[pathlib.PurePosixPath, models.PlannedFile] = {}
        for layer in template.layers:
            rendered.update((f.path, f) for f in self._renderer.render(layer, context))
        fallback = (
            () if template.own_base else self._renderer.render(enums.TemplateKind.MEMBER, context)
        )
        plan = models.MemberPlan.build(workspace, spec, rendered.values(), fallback)
        self._ensure_no_conflicts(plan)
        return plan

    def _layer(self, directory: pathlib.Path | None, name: str) -> models.Layer | None:
        """Return one template layer: the project's if it has it, else mothership's.

        Args:
            directory: The project's templates directory, if any.
            name: The layer, e.g. `member-image`.

        Returns:
            The layer, or None if neither has it.
        """
        if directory is not None and self._file_system.exists(directory / name):
            return directory / name
        return enums.TemplateKind.named(name)

    def execute(self, plan: models.MemberPlan, *, sync: bool) -> results.NewMemberResult:
        """Write the member, edit the workspace and the dependents, then sync.

        A failing sync is reported, not raised: the files are already written, and the
        user can rerun it once the cause is fixed.

        Args:
            plan: The plan from `plan()`.
            sync: Run `uv sync` in the workspace afterwards.

        Returns:
            What was done and how the sync went.

        Raises:
            FileConflictError: If a planned file appeared since `plan()` was made.
        """
        self._ensure_no_conflicts(plan)
        for planned in plan.files:
            self._file_system.write_text(plan.target(planned), planned.content)
        self._workspaces.record_deploy(plan.workspace, plan.spec.path.directory, plan.spec.deploy)
        if plan.new_group:
            self._workspaces.add_group(plan.workspace, plan.spec.path.group)
        for dependent in plan.spec.dependents:
            self._workspaces.add_dependency(plan.workspace, dependent, plan.spec.name)
        root = plan.workspace.root
        return results.NewMemberResult(
            plan=plan,
            sync=results.StepResult.of(lambda: self._package_manager.sync(root))
            if sync
            else results.StepResult(enums.StepStatus.SKIPPED),
        )

    def _ensure_no_conflicts(self, plan: models.MemberPlan) -> None:
        """Refuse to go on if any planned file already exists: mothership never overwrites.

        Args:
            plan: The plan to check.

        Raises:
            FileConflictError: Listing every planned path that already exists.
        """
        existing = [
            path
            for path, planned in zip(plan.paths, plan.files, strict=True)
            if self._file_system.exists(plan.target(planned))
        ]
        if existing:
            raise exceptions.FileConflictError(existing)
