"""Tests for `mothership.adapters.cli.models.question`."""

import pytest

from mothership.adapters.cli.models import question
from mothership.domain import models

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("default", "expected"),
    [
        ("nostromo", "nostromo"),
        (("apps", "libs", "services"), "apps, libs, services"),
        (80, "80"),
    ],
)
def test_from_option_writes_the_default_as_prompt_text(default: object, expected: str) -> None:
    """The option's default becomes prompt text; a tuple becomes a comma-separated list."""
    # GIVEN an option with a default: `default`
    opt = models.Option(flag="--ship", short="-s", label="Ship", help="Ship.", default=default)

    # WHEN building a question from it
    built = question.Question.from_option(opt, str)

    # THEN the default is shown as prompt text
    assert built.default == expected


def test_from_option_takes_the_flag_label_and_parser() -> None:
    """The question names the option's long flag in errors and prompts with its label."""
    # GIVEN an option
    opt = models.Option(flag="--ship", short="-s", label="Ship", help="Ship.", default="")

    # WHEN building a question from it with the project name parser
    built = question.Question.from_option(opt, models.ProjectName.parse)

    # THEN the question has the option's flag, label and parser
    assert built.option == "--ship"
    assert built.label == "Ship"
    assert built.parse("Sulaco") == models.ProjectName("sulaco")


def test_from_argument_takes_the_name_label_and_default() -> None:
    """A question for an argument is named after it in errors and has its label."""
    # GIVEN a positional argument
    arg = models.Argument(name="SHIP", label="Which ship", help="The ship.")

    # WHEN building a question from it
    built = question.Question.from_argument(arg, models.ProjectName.parse)

    # THEN the question has the argument's name, label and empty default
    assert (built.option, built.label, built.default) == ("SHIP", "Which ship", "")
    assert built.parse("Sulaco") == models.ProjectName("sulaco")


def test_parsed_by_swaps_only_the_parser() -> None:
    """A question parsed by another function keeps its flag, label and default."""
    # GIVEN a question that parses project names
    opt = models.Option(flag="--ship", label="Ship", help="Ship.", default="nostromo")
    original = question.Question.from_option(opt, models.ProjectName.parse)

    # WHEN giving it a parser that measures the answer
    measuring = original.parsed_by(len)

    # THEN only the parser changed
    assert (measuring.option, measuring.label, measuring.default) == ("--ship", "Ship", "nostromo")
    assert measuring.parse("sulaco") == 6
