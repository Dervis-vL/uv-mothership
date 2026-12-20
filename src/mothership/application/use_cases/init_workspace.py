"""Create a new workspace root: ``uvx uv-mothership init`` or ``mother init``."""

import pathlib
from collections.abc import Callable

from mothership.application import ports, results
from mothership.domain import enums, exceptions, models


class InitWorkspaceUseCase:
    """Plan, then write a new workspace root, and optionally run `git init` and/or `uv sync`.

    The work is split in two so the driving adapter can show the plan and ask for
    confirmation in between: `plan` touches nothing, `execute` writes.
    """

    def __init__(
        self,
        *,
        file_system: ports.IFileSystem,
        renderer: ports.ITemplateRenderer,
        version_control: ports.IVersionControl,
        package_manager: ports.IPackageManager,
        mothership_version: str,
    ) -> None:
        """Create the use case.

        Args:
            file_system: Where the files are written.
            renderer: Renders the workspace templates.
            version_control: Runs `git init`.
            package_manager: Reports its version and runs `uv sync`.
            mothership_version: The running mothership version, pinned as the minimum
                in the new workspace's dev dependencies.
        """
        self._file_system = file_system
        self._renderer = renderer
        self._version_control = version_control
        self._package_manager = package_manager
        self._mothership_version = mothership_version

    def plan(self, root: pathlib.Path, spec: models.WorkspaceSpec) -> models.ScaffoldPlan:
        """Decide every file to create, without touching the disk.

        Args:
            root: The target directory; it may not exist yet.
            spec: What the user chose.

        Returns:
            The files to create.

        Raises:
            FileConflictError: If any planned file already exists.
        """
        context = {
            **spec.template_context(),
            "uv_version": self._package_manager.version(),
            "mothership_version": self._mothership_version,
        }
        rendered = self._renderer.render(enums.TemplateKind.WORKSPACE, context)
        plan = models.ScaffoldPlan.for_workspace(root, spec, rendered)
        self._ensure_no_conflicts(plan)
        return plan

    def execute(
        self, plan: models.ScaffoldPlan, *, init_git: bool, sync: bool
    ) -> results.InitWorkspaceResult:
        """Write the planned files, then run the optional steps.

        A failing optional step is reported, not raised: the files are already written,
        and the user can rerun the step once the cause is fixed.

        Args:
            plan: The plan from `plan()`.
            init_git: Run `git init` unless the root is already inside a repository.
            sync: Run `uv sync` in the new workspace.

        Returns:
            What was written and how the optional steps went.

        Raises:
            FileConflictError: If a planned file appeared since `plan()` was made.
        """
        self._ensure_no_conflicts(plan)
        for planned in plan.files:
            self._file_system.write_text(plan.target(planned), planned.content)
        return results.InitWorkspaceResult(
            plan=plan,
            git=self._init_git(plan.root)
            if init_git
            else results.StepResult(enums.StepStatus.SKIPPED),
            sync=self._sync(plan.root) if sync else results.StepResult(enums.StepStatus.SKIPPED),
        )

    def _ensure_no_conflicts(self, plan: models.ScaffoldPlan) -> None:
        """Refuse to go on if any planned file already exists: mothership never overwrites.

        Args:
            plan: The plan to check.

        Raises:
            FileConflictError: Listing every planned path that already exists.
        """
        existing = [p.path for p in plan.files if self._file_system.exists(plan.target(p))]
        if existing:
            raise exceptions.FileConflictError(existing)

    def _init_git(self, root: pathlib.Path) -> results.StepResult:
        """Run `git init`, unless the root is already inside a repository.

        Args:
            root: The workspace root.

        Returns:
            The outcome.
        """
        if self._version_control.is_repository(root):
            return results.StepResult(enums.StepStatus.NOT_NEEDED)
        return self._run_step(lambda: self._version_control.init(root))

    def _sync(self, root: pathlib.Path) -> results.StepResult:
        """Run `uv sync` in the new workspace.

        Args:
            root: The workspace root.

        Returns:
            The outcome.
        """
        return self._run_step(lambda: self._package_manager.sync(root))

    @staticmethod
    def _run_step(step: Callable[[], results.CommandResult]) -> results.StepResult:
        """Run an optional step, turning a missing tool or a failure into a result.

        Args:
            step: Calls the tool and returns its result.

        Returns:
            DONE, FAILED (with the tool's error output) or TOOL_MISSING.
        """
        try:
            result = step()
        except exceptions.ToolNotFoundError:
            return results.StepResult(enums.StepStatus.TOOL_MISSING)
        if not result.ok:
            return results.StepResult(enums.StepStatus.FAILED, result.stderr.strip())
        return results.StepResult(enums.StepStatus.DONE)
