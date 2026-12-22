"""Ports: the interfaces the use cases need, implemented by the driven adapters.

Ports are `typing.Protocol`s, so an adapter satisfies one by shape, without inheriting.
"""

from mothership.application.ports.file_system import IFileSystem
from mothership.application.ports.package_manager import IPackageManager
from mothership.application.ports.template_renderer import ITemplateRenderer
from mothership.application.ports.version_control import IVersionControl
from mothership.application.ports.workspace_repository import IWorkspaceRepository

__all__ = [
    "IFileSystem",
    "IPackageManager",
    "ITemplateRenderer",
    "IVersionControl",
    "IWorkspaceRepository",
]
