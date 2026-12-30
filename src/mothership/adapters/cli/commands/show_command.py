"""`mother show`: what the workspace is made of."""

import pathlib
from collections.abc import Iterable

from rich.markup import escape

from mothership.adapters.cli.commands import base
from mothership.domain import models


class ShowCommand(base.CliCommand):
    """Reads the workspace with `ShowWorkspaceUseCase` and prints its parts.

    Members are printed in aligned columns (name, version, deploy kinds, directory) of
    plain text rather than a table, so directories stay copy-pasteable.
    """

    NO_VERSION = "-"
    """Shown for a member whose version is dynamic or missing."""

    def run(self) -> None:
        """Print the workspace the current directory is in."""
        with self._handling_errors():
            workspace = self._factory.show_workspace().execute(pathlib.Path.cwd())
        widths = self._widths((*workspace.members, *workspace.excluded))
        self._header(workspace)
        self._groups(workspace, widths)
        self._deployables(workspace)
        self._excluded(workspace, widths)

    def _header(self, workspace: models.Workspace) -> None:
        """Print the workspace's name, root, Python and counts.

        Args:
            workspace: The workspace.
        """
        root = escape(str(workspace.root))
        self._output.info(f"\n🛸 [bold]Workspace {escape(workspace.root.name)}[/bold] {root}")
        counts = [
            f"Python {workspace.python}",
            self._count(len(workspace.members), "member"),
            f"{len(workspace.excluded)} excluded",
        ]
        self._output.info(f"[dim]{' · '.join(counts)}[/dim]")

    def _groups(self, workspace: models.Workspace, widths: tuple[int, int, int]) -> None:
        """Print each `members` glob with the members it finds.

        Args:
            workspace: The workspace.
            widths: The widths of the name, version and deploy columns.
        """
        self._output.info("\n[bold]Groups and members[/bold]")
        grouped = workspace.by_pattern()
        if not grouped:
            message = escape("none: [tool.uv.workspace] members is empty")
            self._output.info(f"  [dim]{message}[/dim]")
        for pattern, members in grouped.items():
            group = pathlib.PurePosixPath(pattern).parts[0]
            default = workspace.default_deploy(group)
            note = f" [dim](new members: {default})[/dim]" if default else ""
            self._output.info(f"  {escape(pattern)}{note}")
            if not members:
                self._output.info("    [dim]no members yet[/dim]")
            for member in members:
                self._output.info(f"    {self._row(member, widths)}")

    def _deployables(self, workspace: models.Workspace) -> None:
        """Print the members that ship, per deploy kind.

        Args:
            workspace: The workspace.
        """
        self._output.info("\n[bold]Deployables[/bold]")
        deployables = workspace.deployables()
        if not deployables:
            message = escape("none: no member has a [tool.mothership] deploy kind")
            self._output.info(f"  [dim]{message}[/dim]")
        width = max((len(str(kind)) for kind in deployables), default=0)
        for kind, members in deployables.items():
            names = ", ".join(str(member.name) for member in members)
            self._output.info(f"  {kind!s:<{width}}  {names}")

    def _excluded(self, workspace: models.Workspace, widths: tuple[int, int, int]) -> None:
        """Print the projects `exclude` takes out of the workspace, with the glob that does.

        Args:
            workspace: The workspace.
            widths: The widths of the name, version and deploy columns.
        """
        self._output.info(
            "\n[bold]Excluded[/bold] [dim](in a group, but not installed, locked or checked)[/dim]"
        )
        if not workspace.excluded:
            self._output.info("  [dim]none[/dim]")
        for member in workspace.excluded:
            glob = escape(f"(exclude: {workspace.exclusion(member.path)})")
            self._output.info(f"  {self._row(member, widths)}  [dim]{glob}[/dim]")

    def _row(self, member: models.Member, widths: tuple[int, int, int]) -> str:
        """Format one member as aligned columns: name, version, deploy kinds, directory.

        Args:
            member: The member.
            widths: The widths of the name, version and deploy columns.

        Returns:
            The row, with the directory dimmed.
        """
        name, version, deploy = self._cells(member)
        name_width, version_width, deploy_width = widths
        return (
            f"{name:<{name_width}}  {version:<{version_width}}  {deploy:<{deploy_width}}  "
            f"[dim]{escape(str(member.path))}[/dim]"
        )

    def _widths(self, members: Iterable[models.Member]) -> tuple[int, int, int]:
        """Return the column widths that fit every member.

        Args:
            members: The members and excluded projects, which share the columns.

        Returns:
            The widths of the name, version and deploy columns.
        """
        cells = [self._cells(member) for member in members]
        name, version, deploy = (max((len(row[i]) for row in cells), default=0) for i in range(3))
        return name, version, deploy

    def _cells(self, member: models.Member) -> tuple[str, str, str]:
        """Return a member's name, version and deploy kinds as text.

        Args:
            member: The member.

        Returns:
            The three cells; the version is `-` if it is dynamic or missing.
        """
        return str(member.name), member.version or self.NO_VERSION, str(member.deploy)

    @staticmethod
    def _count(number: int, noun: str) -> str:
        """Write a count with its noun, e.g. `1 member` or `3 members`.

        Args:
            number: How many.
            noun: The singular noun.

        Returns:
            The count.
        """
        return f"{number} {noun}{'' if number == 1 else 's'}"
