"""One value the CLI needs: from a flag, else a prompt, else a default."""

import dataclasses
from collections.abc import Callable
from typing import Self

import typer

from mothership.adapters.cli import console_output
from mothership.domain import exceptions, models


@dataclasses.dataclass(frozen=True, slots=True)
class Question[T]:
    """A value with a flag, a prompt label, a default and a parser.

    Attributes:
        option: The long flag, e.g. `--python`, named in errors.
        label: The prompt text.
        default: The answer used when the user just presses enter, or with `--yes`.
        parse: Turns the raw text into a domain value; raises `InvalidValueError`.
    """

    option: str
    label: str
    default: str
    parse: Callable[[str], T]

    @classmethod
    def from_option[U](
        cls, option: models.Option[object], parse: Callable[[str], U]
    ) -> "Question[U]":
        """Build the question for an option, with its default written as prompt text.

        Args:
            option: The option object that holds the flag, label and default.
            parse: Turns the raw text into a domain value; raises `InvalidValueError`.

        Returns:
            The question, e.g. with default `"apps, libs, services"` for a tuple.
        """
        default = option.default
        text = ", ".join(map(str, default)) if isinstance(default, tuple) else str(default)
        return Question(option.flag, option.label, text, parse)

    @classmethod
    def from_argument[U](
        cls, argument: models.Argument, parse: Callable[[str], U]
    ) -> "Question[U]":
        """Build the question for a positional argument, asked when it is left out.

        Args:
            argument: The argument object that holds the name, label and default.
            parse: Turns the raw text into a domain value; raises `InvalidValueError`.

        Returns:
            The question, named after the argument in errors.
        """
        return Question(argument.name, argument.label, argument.default, parse)

    def parsed_by[U](self, parse: Callable[[str], U]) -> "Question[U]":
        """Return the same question with another parser, e.g. one that knows the workspace.

        Args:
            parse: Turns the raw text into a domain value; raises `InvalidValueError`.

        Returns:
            A copy of this question.
        """
        return Question(self.option, self.label, self.default, parse)

    def with_default(self, default: str) -> Self:
        """Return the same question with another default.

        Args:
            default: The new default, e.g. the target directory's name.

        Returns:
            A copy of this question.
        """
        return dataclasses.replace(self, default=default)

    def resolve(self, given: str | None, *, ask: bool, output: console_output.ConsoleOutput) -> T:
        """Get the value: the flag if given, else a prompt, else the default.

        A bad flag value fails at once; a bad prompt answer is explained and asked again.

        Args:
            given: The flag value, or None if the flag was not used.
            ask: Whether prompting is allowed (False with `--yes`).
            output: Where to explain a rejected answer.

        Returns:
            The parsed value.

        Raises:
            typer.BadParameter: If the flag value, or the default without prompting,
                is invalid.
        """
        if given is not None or not ask:
            raw = self.default if given is None else given
            try:
                return self.parse(raw)
            except exceptions.InvalidValueError as exc:
                raise typer.BadParameter(str(exc), param_hint=self.option) from None
        while True:
            answer = typer.prompt(self.label, default=self.default, show_default=bool(self.default))
            try:
                return self.parse(answer)
            except exceptions.InvalidValueError as exc:
                output.error(str(exc))
