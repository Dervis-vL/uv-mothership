"""`mother init`: create a new uv workspace monorepo."""

import pathlib

import typer
from rich.markup import escape

from mothership.adapters.cli import commands
from mothership.adapters.cli.commands import base
from mothership.application import results
from mothership.domain import enums, models


class InitCommand(base.CliCommand):
    """Collects the workspace choices, confirms, and runs `InitWorkspaceUseCase`."""

    def run(  # noqa: PLR0913 - one parameter per CLI option
        self,
        directory: pathlib.Path,
        *,
        name: str | None,
        python: str | None,
        groups: str | None,
        coverage: str | None,
        yes: bool,
        git: bool,
        sync: bool,
    ) -> None:
        """Create a workspace root in `directory`.

        Args:
            directory: Where to create the workspace; created if missing.
            name: The `--name` flag, or None to prompt or default to the directory name.
            python: The `--python` flag, or None.
            groups: The `--groups` flag, or None.
            coverage: The `--coverage` flag, or None.
            yes: Never prompt: use flags, then defaults.
            git: Run `git init` unless already inside a repository.
            sync: Run `uv sync` after writing the files.

        Raises:
            typer.Abort: If the user declines the confirmation.
        """
        root = directory.resolve()
        ask = not yes
        if ask:
            self._output.info(
                f"\n🛸 [bold]Launching a new mothership in[/bold] {escape(str(root))}\n"
            )
        spec = models.WorkspaceSpec(
            name=commands.NAME.with_default(root.name).resolve(name, ask=ask, output=self._output),
            python=commands.PYTHON.resolve(python, ask=ask, output=self._output),
            groups=commands.GROUPS.resolve(groups, ask=ask, output=self._output),
            coverage=commands.COVERAGE.resolve(coverage, ask=ask, output=self._output),
        )
        use_case = self._factory.init_workspace()
        with self._handling_errors():
            plan = use_case.plan(root, spec)
            if ask and not typer.confirm(f"\nCreate '{spec.name}' in {root}?", default=True):
                raise typer.Abort
            result = use_case.execute(plan, init_git=git, sync=sync)
        self._report(directory, result)

    def _report(self, directory: pathlib.Path, result: results.InitWorkspaceResult) -> None:
        """Print what was created, how the optional steps went, and what to do next.

        Args:
            directory: The directory as the user gave it, for the `cd` hint.
            result: What the use case did.
        """
        self._output.info("")
        self._output.success(f"Created workspace '{result.plan.spec.name}'")
        for path in result.plan.paths:
            self._output.info(f"  [dim]+[/dim] {escape(str(path))}")
        self._report_git(result.git)
        self._report_sync(result.sync)
        self._next_steps(directory, result)

    def _report_git(self, step: results.StepResult) -> None:
        """Print the outcome of `git init`; skipped or unneeded steps stay silent.

        Args:
            step: The outcome.
        """
        match step.status:
            case enums.StepStatus.DONE:
                self._output.success("Initialised a git repository (branch: main)")
            case enums.StepStatus.TOOL_MISSING:
                self._output.warning("git not found; skipping `git init`")
            case enums.StepStatus.FAILED:
                self._output.warning("Could not run `git init`; skipping")
                self._output.verbatim(step.detail)
            case _:  # skipped, or already inside a repository: nothing to say
                pass

    def _report_sync(self, step: results.StepResult) -> None:
        """Print the outcome of `uv sync`; a skipped step stays silent.

        Args:
            step: The outcome.
        """
        match step.status:
            case enums.StepStatus.DONE:
                self._output.success("Synced the workspace (uv.lock + .venv)")
            case enums.StepStatus.TOOL_MISSING:
                self._output.warning("uv not found; install it, then run `uv sync`")
            case enums.StepStatus.FAILED:
                # The files are written; a failed sync (offline, private index) is fixable.
                self._output.warning("`uv sync` failed; fix the issue below, then rerun it")
                self._output.verbatim(step.detail)
            case _:
                pass

    def _next_steps(self, directory: pathlib.Path, result: results.InitWorkspaceResult) -> None:
        """Print the commands the user runs next.

        Args:
            directory: The directory as the user gave it; no `cd` hint for the current one.
            result: What the use case did; `uv sync` is suggested unless it succeeded.
        """
        self._output.info("\n[bold]Next steps[/bold]")
        if directory != pathlib.Path():
            self._output.info(f"  cd {escape(str(directory))}")
        if result.sync.status is not enums.StepStatus.DONE:
            self._output.info("  uv sync")
        groups = ", ".join(result.plan.spec.groups)
        self._output.info(f"  [dim]add your first member under one of:[/dim] {groups}")
        self._output.info("\n🛸 [bold]Mothership is go.[/bold]")
