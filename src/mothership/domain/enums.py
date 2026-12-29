"""Closed sets of values used across the layers."""

from collections.abc import Iterable
from enum import Flag, StrEnum, auto

from mothership.domain import exceptions


class SupportedPyVersions(StrEnum):
    """The supported (and tested for support) Python versions."""

    PY312 = "3.12"
    PY313 = "3.13"
    PY314 = "3.14"
    PY315 = "3.15"

    @property
    def tag(self) -> str:
        """Target tag used by ruff and friends, e.g. ``py314``."""
        return self.name.lower()

    @classmethod
    def listing(cls) -> str:
        """Return the supported versions, e.g. `"3.12, 3.13 or 3.14"`.

        Returns:
            The versions in definition order, joined for a sentence.
        """
        *rest, last = (member.value for member in cls)
        return f"{', '.join(rest)} or {last}" if rest else last


class TemplateKind(StrEnum):
    """A bundled template tree that can be rendered.

    The value is the name of the template directory. A member is rendered from `member`,
    then from the layer of each way it is deployed (`member-image`).
    """

    WORKSPACE = "workspace"
    MEMBER = "member"
    MEMBER_IMAGE = "member-image"

    @classmethod
    def named(cls, name: str) -> "TemplateKind | None":
        """Return the bundled template tree with a directory name.

        Args:
            name: The directory name, e.g. `member-image`.

        Returns:
            The template kind, or None if mothership has no template tree by that name.
        """
        return next((kind for kind in cls if kind.value == name), None)


class DeployKind(Flag):
    """How a member is shipped, written as `[tool.mothership] deploy` in its pyproject.toml.

    A member may ship in several ways: combine kinds with `|` (`WHEEL | IMAGE`). `NONE`
    is a member that ships nothing on its own. Iterating gives the single kinds in the
    order below, so equal combinations always read the same.
    """

    NONE = 0
    """Not shipped on its own, e.g. a service used inside an app's image."""

    WHEEL = auto()
    """A wheel, published to a package index such as PyPI."""

    IMAGE = auto()
    """A container image, pushed to a registry."""

    BUNDLE = auto()
    """The member's wheel with its workspace dependencies' wheels, e.g. for Databricks."""

    @classmethod
    def parse(cls, raw: str | Iterable[str]) -> "DeployKind":
        """Parse a comma-separated string or an iterable of kinds.

        Args:
            raw: E.g. `"wheel, image"`, `["image"]`, or `"none"` / `""` for none.

        Returns:
            The combined kinds, whatever the order or case given.

        Raises:
            InvalidValueError: If a kind is unknown, or `none` is given with others.
        """
        items = raw.split(",") if isinstance(raw, str) else raw
        names = [item.strip().lower() for item in items if item.strip()]
        deploy = cls.NONE
        for name in names:
            try:
                deploy |= cls[name.upper()]
            except KeyError:
                known = ", ".join(str(kind) for kind in cls)
                msg = f"'{name}' is not a deploy kind: use {known}, or {cls.NONE}"
                raise exceptions.InvalidValueError(msg) from None
        if deploy and str(cls.NONE) in names:
            msg = f"'{cls.NONE}' cannot be combined with other deploy kinds"
            raise exceptions.InvalidValueError(msg)
        return deploy

    @property
    def labels(self) -> list[str]:
        """The single kinds as written in TOML, e.g. `["wheel", "image"]`; empty for none."""
        return [str(kind.name).lower() for kind in self]

    @property
    def layers(self) -> list[str]:
        """The member template layer of each single kind, e.g. `["member-image"]`."""
        return [f"member-{label}" for label in self.labels]

    def __str__(self) -> str:
        """Return the kinds as a comma-separated list, e.g. `wheel, image`, or `none`."""
        return ", ".join(self.labels) or str(type(self).NONE.name).lower()


class StepStatus(StrEnum):
    """Outcome of an optional step that runs an external tool, such as `git init`."""

    DONE = "done"
    """The step ran and succeeded."""

    SKIPPED = "skipped"
    """The user asked to skip the step."""

    NOT_NEEDED = "not-needed"
    """Nothing to do, e.g. `git init` inside an existing repository."""

    FAILED = "failed"
    """The tool ran and reported an error."""

    TOOL_MISSING = "tool-missing"
    """The tool is not installed, so the step could not run."""
