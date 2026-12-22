"""Jinja, behind the `ITemplateRenderer` port.

Rendering rules, shared by mothership's own templates and a project's:
    - paths are templates too, so `src/{{ module }}/__init__.py` works;
    - only a file ending in `.jinja` is rendered, and loses the suffix; any other file is
      copied as it is, so text like `${{ github.token }}` is safe in it;
    - a leading `dot-` becomes `.` (`dot-gitignore` -> `.gitignore`);
    - editor and cache leftovers (`.DS_Store`, `__pycache__`) are skipped.
"""

import json
import pathlib
from collections.abc import Iterator, Mapping
from importlib.resources import files
from importlib.resources.abc import Traversable
from typing import Final

import jinja2
from jinja2 import meta

from mothership.domain import enums, exceptions, models

# Config Jinja
_TEMPLATE_SUFFIX: Final[str] = ".jinja"
"""Suffix marking a file as a template; dropped after rendering."""

_DOT_PREFIX: Final[str] = "dot-"
"""Prefix standing in for a leading `.` in template file names."""

_IGNORED: Final[frozenset[str]] = frozenset({".DS_Store", "__pycache__"})
"""Names in a template tree that are never part of the template."""

type _Node = Traversable | pathlib.Path
"""A file or directory of a template tree: in the package, or on disk."""


class JinjaTemplateRenderer:
    """Implements `ITemplateRenderer` with Jinja, for bundled or on-disk template trees."""

    def __init__(self, templates: _Node | None = None) -> None:
        """Create the renderer.

        Args:
            templates: The directory holding one subdirectory per bundled template kind.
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

    def variables(self, template: enums.TemplateKind | pathlib.Path) -> frozenset[str]:
        """Return the variables a template's paths and `.jinja` files use.

        Args:
            template: A bundled template kind, or a template directory on disk.

        Returns:
            The variable names.

        Raises:
            TemplateError: If a path or file is not valid Jinja, or not text.
        """
        found: set[str] = set()
        for template_path, node in self._walk(self._root(template), pathlib.PurePosixPath()):
            found |= self._variables_in(str(template_path), str(template_path))
            if template_path.suffix == _TEMPLATE_SUFFIX:
                found |= self._variables_in(self._read(node, template_path), str(template_path))
        return frozenset(found)

    def render(
        self, template: enums.TemplateKind | pathlib.Path, context: Mapping[str, object]
    ) -> list[models.PlannedFile]:
        """Render every file of a template.

        Args:
            template: A bundled template kind, or a template directory on disk.
            context: The template variables.

        Returns:
            The rendered files, in template tree order.

        Raises:
            TemplateError: If a path or file cannot be rendered, or is not text.
        """
        planned = []
        for template_path, node in self._walk(self._root(template), pathlib.PurePosixPath()):
            where = str(template_path)
            rendered_path = pathlib.PurePosixPath(self._render_text(where, context, where))
            content = self._read(node, template_path)
            if template_path.suffix == _TEMPLATE_SUFFIX:
                content = self._render_text(content, context, where)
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

    def _root(self, template: enums.TemplateKind | pathlib.Path) -> _Node:
        """Return the directory of a template.

        Args:
            template: A bundled template kind, or a template directory on disk.

        Returns:
            The bundled kind's directory, or the given directory.
        """
        if isinstance(template, enums.TemplateKind):
            return self._templates / template.value
        return template

    def _variables_in(self, source: str, where: str) -> set[str]:
        """Return the variables one piece of template text uses.

        Args:
            source: The template text.
            where: The template file, for the error message.

        Returns:
            The variable names.

        Raises:
            TemplateError: If the text is not valid Jinja.
        """
        try:
            return meta.find_undeclared_variables(self._env.parse(source))
        except jinja2.TemplateSyntaxError as exc:
            raise self._error(where, exc) from None

    def _render_text(self, source: str, context: Mapping[str, object], where: str) -> str:
        """Render one piece of template text.

        Args:
            source: The template text.
            context: The template variables.
            where: The template file, for the error message.

        Returns:
            The rendered text.

        Raises:
            TemplateError: If the text cannot be rendered.
        """
        try:
            return self._env.from_string(source).render(context)
        except jinja2.TemplateError as exc:
            raise self._error(where, exc) from None

    @staticmethod
    def _read(node: _Node, where: pathlib.PurePosixPath) -> str:
        """Read a template file as UTF-8 text.

        Args:
            node: The file.
            where: Its path in the template, for the error message.

        Returns:
            The file's text.

        Raises:
            TemplateError: If the file is not UTF-8 text.
        """
        try:
            return node.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            msg = f"template file {where} is not UTF-8 text; mothership only copies text files"
            raise exceptions.TemplateError(msg) from None

    @staticmethod
    def _error(where: str, exc: jinja2.TemplateError) -> exceptions.TemplateError:
        """Build the error for a template that Jinja rejects.

        Args:
            where: The template file.
            exc: Jinja's error.

        Returns:
            The error, for the caller to raise.
        """
        line = getattr(exc, "lineno", None)
        location = where if line is None else f"{where}, line {line}"
        return exceptions.TemplateError(f"template {location}: {exc.message}")

    def _walk(
        self, node: _Node, prefix: pathlib.PurePosixPath
    ) -> Iterator[tuple[pathlib.PurePosixPath, _Node]]:
        """Yield every file below a directory, depth first, in name order.

        Args:
            node: The directory to walk.
            prefix: The path of `node` relative to the template tree's root.

        Yields:
            Each file's relative path and the file itself.
        """
        for child in sorted(node.iterdir(), key=lambda c: c.name):
            if child.name in _IGNORED:
                continue
            path = prefix / child.name
            if child.is_dir():
                yield from self._walk(child, path)
            else:
                yield path, child
