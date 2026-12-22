"""Adapters: the outside world, connected to the application through its ports.

Driving adapters (the CLI) call use cases; driven adapters (git, uv, the file system,
Jinja) implement the ports the use cases need.
"""

from mothership.adapters.clients.git_client import GitClient
from mothership.adapters.clients.uv_client import UvClient
from mothership.adapters.storage.local_file_system import LocalFileSystem
from mothership.adapters.storage.pyproject_workspace_repository import (
    PyprojectWorkspaceRepository,
)
from mothership.adapters.templates.jinja_renderer import JinjaTemplateRenderer

__all__ = [
    "GitClient",
    "JinjaTemplateRenderer",
    "LocalFileSystem",
    "PyprojectWorkspaceRepository",
    "UvClient",
]
