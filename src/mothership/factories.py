"""Composition root: the one place that knows which adapter implements which port.

Adapters ask a factory for ready-to-use use cases.
"""

from mothership import __version__, adapters
from mothership.adapters.clients.process_runner import ProcessRunner
from mothership.application import use_cases


class UseCaseFactory:
    """Builds use cases wired to adapters."""

    def __init__(self, runner: ProcessRunner | None = None) -> None:
        """Create the factory.

        Args:
            runner: Runs external tools for every command line adapter. Defaults to `ProcessRunner`.
        """
        self._runner = ProcessRunner() if runner is None else runner

    def init_workspace(self) -> use_cases.InitWorkspaceUseCase:
        """Build the use case behind `mother init`.

        Returns:
            The use case, wired to the local disk, Jinja, git and uv.
        """
        return use_cases.InitWorkspaceUseCase(
            file_system=adapters.LocalFileSystem(),
            renderer=adapters.JinjaTemplateRenderer(),
            version_control=adapters.GitClient(self._runner),
            package_manager=adapters.UvClient(self._runner),
            mothership_version=__version__,
        )

    def new_member(self) -> use_cases.NewMemberUseCase:
        """Build the use case behind `mother new`.

        Returns:
            The use case, wired to the workspace's pyproject files, the local disk,
            Jinja, git and uv.
        """
        return use_cases.NewMemberUseCase(
            workspaces=adapters.PyprojectWorkspaceRepository(),
            file_system=adapters.LocalFileSystem(),
            renderer=adapters.JinjaTemplateRenderer(),
            version_control=adapters.GitClient(self._runner),
            package_manager=adapters.UvClient(self._runner),
        )

    def show_workspace(self) -> use_cases.ShowWorkspaceUseCase:
        """Build the use case behind `mother show`.

        Returns:
            The use case, wired to the workspace's pyproject files.
        """
        return use_cases.ShowWorkspaceUseCase(workspaces=adapters.PyprojectWorkspaceRepository())
