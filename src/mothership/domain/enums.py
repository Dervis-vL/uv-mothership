"""Closed sets of values used across the layers."""

from enum import StrEnum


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

    The value is the name of the template directory.
    """

    WORKSPACE = "workspace"
    MEMBER = "member"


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
