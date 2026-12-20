"""Fixtures for the CLI tests: a `MothershipCli` wired to a stub process runner."""

import pathlib
from collections.abc import Callable

import pytest

from mothership import factories
from mothership.adapters import cli
from mothership.adapters.clients import process_runner
from mothership.application import results
from mothership.domain import exceptions

type Answers = dict[str, results.CommandResult | None]
"""Chosen results, keyed by a command's first two words; None plays a missing tool."""


class StubRunner(process_runner.ProcessRunner):
    """Answers chosen commands (by their first two words); runs everything else for real."""

    def __init__(self, answers: Answers) -> None:
        """Choose the answers; commands without one run for real."""
        self.answers = answers

    def run(self, *args: str, cwd: pathlib.Path | None = None) -> results.CommandResult:
        """Return the chosen answer, raise for a missing tool, or run the command."""
        key = " ".join(args[:2])
        if key not in self.answers:
            return super().run(*args, cwd=cwd)
        answer = self.answers[key]
        if answer is None:
            raise exceptions.ToolNotFoundError(args[0])
        return answer


@pytest.fixture
def make_cli() -> Callable[..., cli.MothershipCli]:
    """Build a CLI whose external commands follow the given answers."""

    def build(answers: Answers | None = None) -> cli.MothershipCli:
        return cli.MothershipCli(factories.UseCaseFactory(StubRunner(answers or {})))

    return build
