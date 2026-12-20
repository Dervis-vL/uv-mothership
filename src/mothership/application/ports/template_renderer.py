"""Port for rendering bundled templates into planned files."""

from collections.abc import Mapping
from typing import Protocol

from mothership.domain import enums, models


class ITemplateRenderer(Protocol):
    """Turns a bundled template tree into files, without touching the disk."""

    def render(
        self, kind: enums.TemplateKind, context: Mapping[str, object]
    ) -> list[models.PlannedFile]:
        """Render every template of one kind.

        Args:
            kind: Which template tree to render.
            context: The template variables.

        Returns:
            The rendered files, with paths relative to the target directory.
        """
        ...
