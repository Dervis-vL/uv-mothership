"""What use cases report back to the driving adapter, which decides how to show it."""

import dataclasses
from collections.abc import Callable
from typing import Self

from mothership.domain import enums, exceptions, models


@dataclasses.dataclass(frozen=True, slots=True)
class CommandResult:
    """What an external command returned, independent of how it was run.

    Attributes:
        returncode: The process exit code; 0 means success.
        stdout: Captured standard output.
        stderr: Captured standard error.
    """

    returncode: int
    stdout: str = ""
    stderr: str = ""

    @property
    def ok(self) -> bool:
        """Whether the command succeeded."""
        return self.returncode == 0


@dataclasses.dataclass(frozen=True, slots=True)
class StepResult:
    """The outcome of an optional step that runs an external tool.

    Attributes:
        status: What happened.
        detail: Extra output worth showing, e.g. the tool's error message.
    """

    status: enums.StepStatus
    detail: str = ""

    @classmethod
    def of(cls, step: Callable[[], CommandResult]) -> Self:
        """Run an optional step, turning a missing tool or a failure into a result.

        Args:
            step: Calls the tool and returns its result.

        Returns:
            DONE, FAILED (with the tool's error output) or TOOL_MISSING.
        """
        try:
            result = step()
        except exceptions.ToolNotFoundError:
            return cls(enums.StepStatus.TOOL_MISSING)
        if not result.ok:
            return cls(enums.StepStatus.FAILED, result.stderr.strip())
        return cls(enums.StepStatus.DONE)


@dataclasses.dataclass(frozen=True, slots=True)
class InitWorkspaceResult:
    """What `InitWorkspaceUseCase.execute` did.

    Attributes:
        plan: The files that were written.
        git: The outcome of `git init`.
        sync: The outcome of `uv sync`.
    """

    plan: models.WorkspacePlan
    git: StepResult
    sync: StepResult


@dataclasses.dataclass(frozen=True, slots=True)
class NewMemberResult:
    """What `NewMemberUseCase.execute` did.

    Attributes:
        plan: The files that were written and the files that were edited.
        sync: The outcome of `uv sync`.
    """

    plan: models.MemberPlan
    sync: StepResult
