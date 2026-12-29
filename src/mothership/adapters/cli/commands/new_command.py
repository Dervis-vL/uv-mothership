"""`mother new`: add a member to the workspace."""

import pathlib

import typer
from rich.markup import escape

from mothership.adapters.cli import commands
from mothership.adapters.cli.commands import base
from mothership.application import results
from mothership.domain import enums, models


class NewCommand(base.CliCommand):
    """Reads the workspace, collects the member choices, confirms, and runs `NewMemberUseCase`."""

    def run(  # noqa: PLR0913 - one parameter per CLI option
        self,
        member: str | None,
        *,
        description: str | None,
        dependents: str | None,
        deploy: str | None,
        templates: pathlib.Path | None,
        yes: bool,
        sync: bool,
    ) -> None:
        """Add a member to the workspace the current directory is in.

        Args:
            member: The `MEMBER` argument (`group/name`), or None to prompt.
            description: The `--description` flag, or None.
            dependents: The `--dependents` flag, or None.
            deploy: The `--deploy` flag, or None for the group's default.
            templates: The `--templates` flag, or None for the configured ones.
            yes: Never prompt: use flags, then defaults.
            sync: Run `uv sync` after writing the files.

        Raises:
            typer.Abort: If the user declines the confirmation.
        """
        ask = not yes
        use_case = self._factory.new_member()
        with self._handling_errors():
            workspace = use_case.workspace(pathlib.Path.cwd())
        if ask:
            self._intro(workspace)
        path = self._member(workspace, member, ask=ask)
        kinds = commands.DEPLOY.with_default(str(workspace.default_deploy(path.group))).resolve(
            deploy, ask=ask, output=self._output
        )
        with self._handling_errors():
            member_template = use_case.template(workspace, templates, kinds)
        spec = models.MemberSpec(
            path=path,
            description=commands.DESCRIPTION.resolve(description, ask=ask, output=self._output)
            if member_template.uses("description")
            else "",
            deploy=kinds,
            dependents=self._dependents(workspace, dependents, ask=ask),
        )
        with self._handling_errors():
            plan = use_case.plan(workspace, member_template, spec)
            if ask:
                self._output.info("")
                self._list_changes(plan)
                if not typer.confirm(f"\nAdd '{spec.name}' to the workspace?", default=True):
                    raise typer.Abort
            result = use_case.execute(plan, sync=sync)
        self._report(result, listed=ask)

    def _intro(self, workspace: models.Workspace) -> None:
        """Say which workspace the member joins, and where members live.

        Args:
            workspace: The workspace.
        """
        root = escape(str(workspace.root))
        self._output.info(f"\n🛸 [bold]A new member for the workspace in[/bold] {root}")
        patterns = ", ".join(workspace.patterns) or "none yet"
        self._output.info(f"[dim]Members live in:[/dim] {escape(patterns)}\n")

    def _member(
        self, workspace: models.Workspace, given: str | None, *, ask: bool
    ) -> models.MemberPath:
        """Get the new member: from the argument, else a prompt; a new group is confirmed.

        A group the workspace does not cover yet is easily a typo (`apss/web`), so an
        interactive run asks before creating it, and asks for the member again on no.

        Args:
            workspace: The workspace, which the member is checked against.
            given: The `MEMBER` argument, or None.
            ask: Whether prompting is allowed; without it a new group is created as given.

        Returns:
            The member path.
        """
        question = commands.MEMBER.parsed_by(
            lambda raw: workspace.check_new_member(models.MemberPath.parse(raw))
        )
        path = question.resolve(given, ask=ask, output=self._output)
        while ask and not workspace.covers(path.directory):
            group = path.group
            prompt = f"'{group}' is a new group: create {group}/ and add {group}/* to the members?"
            if typer.confirm(prompt, default=False):
                break
            path = question.resolve(None, ask=ask, output=self._output)
        return path

    def _dependents(
        self, workspace: models.Workspace, given: str | None, *, ask: bool
    ) -> tuple[models.Member, ...]:
        """Get the members that depend on the new one: from the flag, else a prompt.

        Args:
            workspace: The workspace, whose members the names must be.
            given: The `--dependents` flag, or None.
            ask: Whether prompting is allowed.

        Returns:
            The members; none without the flag in a workspace without members.
        """
        if given is None and not workspace.members:
            return ()
        if given is None and ask:
            self._output.info("\n[dim]Members:[/dim]")
            for member in workspace.members:
                self._output.info(f"  {escape(str(member.name))} [dim]({member.path})[/dim]")
        question = commands.DEPENDENTS.parsed_by(
            lambda raw: workspace.dependents(models.ProjectName.parse_many(raw))
        )
        return question.resolve(given, ask=ask, output=self._output)

    def _list_changes(self, plan: models.MemberPlan) -> None:
        """Print every file the plan creates (+) and every file it edits (~).

        Args:
            plan: The plan.
        """
        for path in plan.paths:
            self._output.info(f"  [dim]+[/dim] {escape(str(path))}")
        if plan.new_group:
            members = escape(f"{plan.spec.path.group}/*")
            self._output.info(f"  [dim]~[/dim] pyproject.toml [dim](members: + {members})[/dim]")
        for dependent in plan.spec.dependents:
            pyproject = escape(str(dependent.path / plan.PYPROJECT))
            self._output.info(
                f"  [dim]~[/dim] {pyproject} [dim](depends on {plan.spec.name})[/dim]"
            )

    def _remind_dockerfiles(self, plan: models.MemberPlan) -> None:
        """Tell which existing Dockerfiles need the new member, with the lines to add.

        Image Dockerfiles list every member's project files, and the sources of the
        members the image depends on.

        Args:
            plan: The plan that was carried out.
        """
        new = plan.spec.path.directory
        for image in plan.images_to_update:
            dockerfile = escape(str(image.path / "Dockerfile"))
            self._output.warning(f"{dockerfile} lists every member: add {escape(str(new))}")
            self._output.verbatim(f"  COPY {new}/pyproject.toml {new}/README.md {new}/")
            if image in plan.spec.dependents:
                self._output.verbatim(f"  COPY {new}/src {new}/src")

    def _report(self, result: results.NewMemberResult, *, listed: bool) -> None:
        """Print what was done, how the sync went, and what to do next.

        Args:
            result: What the use case did.
            listed: Whether the changes were already listed before confirming.
        """
        plan = result.plan
        directory = escape(str(plan.spec.path.directory))
        self._output.info("")
        deploy = f"[dim](deploy: {plan.spec.deploy})[/dim]"
        self._output.success(f"Added member '{plan.spec.name}' in {directory} {deploy}")
        if not listed:
            self._list_changes(plan)
        self._report_sync(result.sync)
        self._remind_dockerfiles(plan)
        self._output.info("\n[bold]Next steps[/bold]")
        if result.sync.status is not enums.StepStatus.DONE:
            self._output.info("  uv sync")
        changelog = escape(str(plan.spec.path.directory / plan.workspace.release.changelog))
        self._output.info(f"  [dim]code goes in[/dim] {directory}")
        self._output.info(
            f"  [dim]record changes under {escape('[Unreleased]')} in[/dim] {changelog}"
        )
        self._output.info(f"\n🛸 [bold]Welcome aboard, {plan.spec.name}.[/bold]")
