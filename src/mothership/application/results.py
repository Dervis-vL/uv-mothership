"""What use cases report back to the driving adapter, which decides how to show it."""

from dataclasses import dataclass

from mothership.domain.enums import StepStatus
from mothership.domain.models import ScaffoldPlan


@dataclass(frozen=True, slots=True)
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


@dataclass(frozen=True, slots=True)
class StepResult:
    """The outcome of an optional step that runs an external tool.

    Attributes:
        status: What happened.
        detail: Extra output worth showing, e.g. the tool's error message.
    """

    status: StepStatus
    detail: str = ""


@dataclass(frozen=True, slots=True)
class InitWorkspaceResult:
    """What `InitWorkspaceUseCase.execute` did.

    Attributes:
        plan: The files that were written.
        git: The outcome of `git init`.
        sync: The outcome of `uv sync`.
    """

    plan: ScaffoldPlan
    git: StepResult
    sync: StepResult
