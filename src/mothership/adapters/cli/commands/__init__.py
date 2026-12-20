"""One class per CLI command; each turns flags and prompts into a use case call."""

from mothership.adapters.cli import models as cli_models
from mothership.domain import constants, models

NAME = cli_models.Question.from_option(constants.NAME_OPTION, models.ProjectName.parse)
"""The project name; its default is set per call to the target directory's name."""

PYTHON = cli_models.Question.from_option(constants.PYTHON_OPTION, models.PythonVersion.parse)
"""The workspace Python version."""

GROUPS = cli_models.Question.from_option(constants.GROUPS_OPTION, models.MemberGroups.parse)
"""The member directories."""

COVERAGE = cli_models.Question.from_option(
    constants.COVERAGE_OPTION, models.CoverageThreshold.parse
)
"""The coverage threshold."""

__all__ = [
    "COVERAGE",
    "GROUPS",
    "NAME",
    "PYTHON",
]
