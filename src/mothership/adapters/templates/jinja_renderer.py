"""Jinja, behind the `ITemplateRenderer` port.

Rendering rules, shared by every template kind:
    - paths are templates too, so `{{ module }}/__init__.py` works;
    - a `.jinja` suffix is dropped after rendering;
    - a leading `dot-` becomes `.` (`dot-gitignore` -> `.gitignore`);
"""

import json
import pathlib
from collections.abc import Iterator, Mapping
from importlib.resources import files
from importlib.resources.abc import Traversable
from typing import Final

import jinja2

from mothership.domain import enums, models

# Config Jinja
_TEMPLATE_SUFFIX: Final[str] = ".jinja"
"""Suffix marking a file as a template; dropped after rendering."""

_DOT_PREFIX: Final[str] = "dot-"
"""Prefix standing in for a leading `.` in template file names."""


class JinjaTemplateRenderer:
    """Implements `ITemplateRenderer` with Jinja and the bundled template trees."""

    def __init__(self, templates: Traversable | pathlib.Path | None = None) -> None:
        """Create the renderer.

        Args:
            templates: The directory holding one subdirectory per template kind.
        """
        self._templates = files(__package__ or __name__) if templates is None else templates
        self._env = jinja2.Environment(
            autoescape=False,  # noqa: S701 - we render TOML and Markdown, never HTML
            keep_trailing_newline=True,
            undefined=jinja2.StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._env.filters["toml"] = self.toml_string

    def render(
        self, kind: enums.TemplateKind, context: Mapping[str, object]
    ) -> list[models.PlannedFile]:
        """Render every template of one kind.

        Args:
            kind: Which template tree to render.
            context: The template variables.

        Returns:
            The rendered files, in template tree order.
        """
        planned = []
        for template_path, source in self._walk(
            node=self._templates / kind.value, prefix=pathlib.PurePosixPath()
        ):
            rendered_path = pathlib.PurePosixPath(
                self._env.from_string(str(template_path)).render(context)
            )
            content = self._env.from_string(source.read_text(encoding="utf-8")).render(context)
            planned.append(models.PlannedFile(self.output_path(rendered_path), content))
        return planned

    @staticmethod
    def output_path(template_path: pathlib.PurePosixPath) -> pathlib.PurePosixPath:
        """Apply the file name rules: `dot-` becomes `.`, `.jinja` is dropped.

        Args:
            template_path: The (rendered) path of a template file.

        Returns:
            The path of the file it produces.
        """
        parts = [
            "." + part.removeprefix(_DOT_PREFIX) if part.startswith(_DOT_PREFIX) else part
            for part in template_path.parts
        ]
        path = pathlib.PurePosixPath(*parts)
        return path.with_suffix("") if path.suffix == _TEMPLATE_SUFFIX else path

    @staticmethod
    def toml_string(value: str) -> str:
        """Quote a value as a TOML basic string (the `toml` template filter).

        Args:
            value: The raw text.

        Returns:
            The quoted, escaped string; JSON string escaping is valid TOML.
        """
        return json.dumps(value, ensure_ascii=False)

    def _walk(
        self, node: Traversable | pathlib.Path, prefix: pathlib.PurePosixPath
    ) -> Iterator[tuple[pathlib.PurePosixPath, Traversable | pathlib.Path]]:
        """Yield every file below a directory, depth first, in name order.

        Args:
            node: The directory to walk.
            prefix: The path of `node` relative to the template tree's root.

        Yields:
            Each file's relative path and the file itself.
        """
        for child in sorted(node.iterdir(), key=lambda c: c.name):
            path = prefix / child.name
            if child.is_dir():
                yield from self._walk(child, path)
            else:
                yield path, child
