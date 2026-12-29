"""One class per CLI command; each turns flags and prompts into a use case call."""

from mothership.adapters.cli import models as cli_models
from mothership.domain import constants, enums, models

NAME = cli_models.Question.from_option(constants.NAME_OPTION, models.ProjectName.parse)
"""The project name; its default is set per call to the target directory's name."""

PYTHON = cli_models.Question.from_option(constants.PYTHON_OPTION, models.PythonVersion.parse)
"""The workspace Python version."""

GROUPS = cli_models.Question.from_option(constants.GROUPS_OPTION, models.GroupNames.parse)
"""The member directories."""

COVERAGE = cli_models.Question.from_option(
    constants.COVERAGE_OPTION, models.CoverageThreshold.parse
)
"""The coverage threshold."""

MEMBER = cli_models.Question.from_argument(constants.MEMBER_ARGUMENT, models.MemberPath.parse)
"""The new member, as group/name; per call, parsed so that it is checked against the workspace."""

DESCRIPTION = cli_models.Question.from_option(constants.DESCRIPTION_OPTION, str.strip)
"""The new member's description."""

DEPENDENTS = cli_models.Question.from_option(
    constants.DEPENDENTS_OPTION, models.ProjectName.parse_many
)
"""The members that depend on the new one; per call, parsed so that they are looked up."""

DEPLOY = cli_models.Question.from_option(constants.DEPLOY_OPTION, enums.DeployKind.parse)
"""How the new member is deployed; per call, its default is the group's."""

__all__ = [
    "COVERAGE",
    "DEPENDENTS",
    "DEPLOY",
    "DESCRIPTION",
    "GROUPS",
    "MEMBER",
    "NAME",
    "PYTHON",
]
