"""Port for rendering templates into planned files."""

import pathlib
from collections.abc import Mapping
from typing import Protocol

from mothership.domain import enums, models


class ITemplateRenderer(Protocol):
    """Turns a template tree into files, without touching the disk.

    A template is one of mothership's own (a `TemplateKind`) or a directory on disk.
    """

    def variables(self, template: enums.TemplateKind | pathlib.Path) -> frozenset[str]:
        """Return the variables a template's paths and files use.

        Args:
            template: Mothership's own template of that kind, or a template directory.

        Returns:
            The names of the variables, e.g. `{"name", "module"}`.

        Raises:
            TemplateError: If a path or file is not a valid template.
        """
        ...

    def render(
        self, template: enums.TemplateKind | pathlib.Path, context: Mapping[str, object]
    ) -> list[models.PlannedFile]:
        """Render every file of a template.

        Args:
            template: Mothership's own template of that kind, or a template directory.
            context: The template variables.

        Returns:
            The rendered files, with paths relative to the target directory.

        Raises:
            TemplateError: If a path or file cannot be rendered.
        """
        ...
