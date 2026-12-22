"""What the user chose for a new workspace."""

import dataclasses

from mothership.domain import constants
from mothership.domain.models import values


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class WorkspaceSpec:
    """Everything the user decides about a new workspace root.

    Attributes:
        name: The workspace (project) name.
        python: The Python version the workspace targets; members default to it.
        groups: The directories that hold members.
        coverage: The coverage threshold for the whole workspace.
    """

    name: values.ProjectName
    python: values.PythonVersion = dataclasses.field(
        default_factory=lambda: values.PythonVersion(constants.PYTHON_OPTION.default)
    )
    groups: values.GroupNames = dataclasses.field(
        default_factory=lambda: values.GroupNames(constants.GROUPS_OPTION.default)
    )
    coverage: values.CoverageThreshold = dataclasses.field(
        default_factory=lambda: values.CoverageThreshold(constants.COVERAGE_OPTION.default)
    )

    def template_context(self) -> dict[str, object]:
        """Plain values for the workspace templates.

        Returns:
            Template variables: `name`, `python`, `python_tag`, `groups`, `coverage`.
        """
        return {
            "name": self.name.value,
            "python": self.python.value,
            "python_tag": self.python.tag,
            "groups": list(self.groups.names),
            "coverage": self.coverage.percent,
        }
