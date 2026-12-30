"""The Typer application: wires the CLI commands to a use case factory."""

import pathlib
from collections.abc import Callable
from typing import Annotated

import typer

from mothership import __version__, factories
from mothership.adapters.cli import console_output
from mothership.adapters.cli.commands import init_command, new_command, show_command
from mothership.domain import constants

HELP = "🛸 The mother of all monorepos: tooling for Python monorepos on uv workspaces."


class MothershipCli:
    """The `mother` command line, built around a use case factory.

    Attributes:
        app: The Typer application; call it to run the CLI.
    """

    def __init__(
        self,
        factory: factories.UseCaseFactory | None = None,
        output: console_output.ConsoleOutput | None = None,
    ) -> None:
        """Create the CLI.

        Args:
            factory: Builds the use cases. Defaults to one wired to the real adapters.
            output: Where commands print. Defaults to the terminal.
        """
        self._factory = factories.UseCaseFactory() if factory is None else factory
        self._output = console_output.ConsoleOutput() if output is None else output
        self.app = typer.Typer(
            name="mother",
            help=HELP,
            no_args_is_help=True,
            add_completion=False,
            rich_markup_mode="markdown",
        )
        self.app.callback()(self._root_callback())
        self.app.command("init", help="Create a new uv workspace monorepo, managed by mothership.")(
            self._init
        )
        self.app.command("new", help="Add a member to the workspace you are in.")(self._new)
        self.app.command(
            "show",
            help="Show the workspace you are in: its groups, members, deployables and the "
            "projects excluded from it.",
        )(self._show)

    def _root_callback(self) -> Callable[..., None]:
        """Build the callback for the top-level `--version` option.

        Built here rather than as a method, so its option can name a bound callback;
        annotations are evaluated eagerly before Python 3.14.

        Returns:
            The root callback for `typer.Typer.callback`.
        """

        def root(
            _version: Annotated[
                bool,
                typer.Option(
                    "--version",
                    "-V",
                    help="Show the version and exit.",
                    callback=self._show_version,
                    is_eager=True,
                ),
            ] = False,
        ) -> None:
            """🛸 The mother of all monorepos: tooling for Python monorepos on uv workspaces."""

        return root

    def _show_version(self, value: bool) -> None:
        """Print the version and stop, when `--version` is given.

        Args:
            value: Whether `--version` was given.

        Raises:
            typer.Exit: After printing the version.
        """
        if value:
            self._output.info(f"uv-mothership {__version__}")
            raise typer.Exit

    def _init(  # noqa: PLR0913, PLR0917 - Typer: one parameter per CLI option
        self,
        directory: Annotated[
            pathlib.Path, typer.Argument(help="Where to create the workspace (created if missing).")
        ] = pathlib.Path(),
        name: Annotated[
            str | None,
            typer.Option(*constants.NAME_OPTION.flags(), help=constants.NAME_OPTION.help),
        ] = None,
        python: Annotated[
            str | None,
            typer.Option(*constants.PYTHON_OPTION.flags(), help=constants.PYTHON_OPTION.help),
        ] = None,
        groups: Annotated[
            str | None,
            typer.Option(*constants.GROUPS_OPTION.flags(), help=constants.GROUPS_OPTION.help),
        ] = None,
        coverage: Annotated[
            str | None,
            typer.Option(*constants.COVERAGE_OPTION.flags(), help=constants.COVERAGE_OPTION.help),
        ] = None,
        yes: Annotated[
            bool, typer.Option("--yes", "-y", help="Never prompt: use flags, then defaults.")
        ] = False,
        git: Annotated[bool, typer.Option(help="Run `git init` if not already in a repo.")] = True,
        sync: Annotated[bool, typer.Option(help="Run `uv sync` after creating the files.")] = True,
    ) -> None:
        """Typer entry for `mother init`; see `InitCommand.run` for the arguments.

        Args:
            directory: Where to create the workspace.
            name: The `--name` flag.
            python: The `--python` flag.
            groups: The `--groups` flag.
            coverage: The `--coverage` flag.
            yes: The `--yes` flag.
            git: The `--git/--no-git` flag.
            sync: The `--sync/--no-sync` flag.
        """
        init_command.InitCommand(self._factory, self._output).run(
            directory,
            name=name,
            python=python,
            groups=groups,
            coverage=coverage,
            yes=yes,
            git=git,
            sync=sync,
        )

    def _new(  # noqa: PLR0913, PLR0917 - Typer: one parameter per CLI option
        self,
        member: Annotated[
            str | None,
            typer.Argument(
                help=constants.MEMBER_ARGUMENT.help,
                metavar=constants.MEMBER_ARGUMENT.name,
                show_default=False,
            ),
        ] = None,
        description: Annotated[
            str | None,
            typer.Option(
                *constants.DESCRIPTION_OPTION.flags(), help=constants.DESCRIPTION_OPTION.help
            ),
        ] = None,
        dependents: Annotated[
            str | None,
            typer.Option(
                *constants.DEPENDENTS_OPTION.flags(), help=constants.DEPENDENTS_OPTION.help
            ),
        ] = None,
        deploy: Annotated[
            str | None,
            typer.Option(*constants.DEPLOY_OPTION.flags(), help=constants.DEPLOY_OPTION.help),
        ] = None,
        templates: Annotated[
            pathlib.Path | None,
            typer.Option(*constants.TEMPLATES_OPTION.flags(), help=constants.TEMPLATES_OPTION.help),
        ] = None,
        yes: Annotated[
            bool, typer.Option("--yes", "-y", help="Never prompt: use flags, then defaults.")
        ] = False,
        sync: Annotated[bool, typer.Option(help="Run `uv sync` after adding the member.")] = True,
    ) -> None:
        """Typer entry for `mother new`; see `NewCommand.run` for the arguments.

        Args:
            member: The `MEMBER` argument.
            description: The `--description` flag.
            dependents: The `--dependents` flag.
            deploy: The `--deploy` flag.
            templates: The `--templates` flag.
            yes: The `--yes` flag.
            sync: The `--sync/--no-sync` flag.
        """
        new_command.NewCommand(self._factory, self._output).run(
            member,
            description=description,
            dependents=dependents,
            deploy=deploy,
            templates=templates,
            yes=yes,
            sync=sync,
        )

    def _show(self) -> None:
        """Typer entry for `mother show`; see `ShowCommand.run`."""
        show_command.ShowCommand(self._factory, self._output).run()


def main() -> None:
    """Run the `mother` / `uv-mothership` command line."""
    MothershipCli().app()
