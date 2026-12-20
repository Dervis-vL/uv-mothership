"""One CLI option: everything needed to declare it, prompt for it and default it."""

import dataclasses
import re
from typing import ClassVar


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Option[T]:
    """A CLI option's flags, help text, prompt label and default.

    Attributes:
        flag: The long flag, e.g. `--python`.
        short: The short flag, e.g. `-p`, or None for none.
        label: The prompt text.
        help: The help text shown by `--help`.
        default: The value used when the user gives none.
    """

    flag: str
    short: str | None = None
    label: str
    help: str
    default: T

    _FLAG: ClassVar[re.Pattern[str]] = re.compile(r"--[a-z][a-z0-9-]*")
    _SHORT: ClassVar[re.Pattern[str]] = re.compile(r"-[a-zA-Z]")

    def __post_init__(self) -> None:
        """Reject a malformed long or short flag; a programming error, not user input.

        Raises:
            ValueError: If `flag` is not `--name` or `short` is not `-` plus one letter.
        """
        if not self._FLAG.fullmatch(self.flag):
            msg = f"'{self.flag}' is not a long flag like '--name'"
            raise ValueError(msg)
        if self.short is not None and not self._SHORT.fullmatch(self.short):
            msg = f"'{self.short}' is not a short flag like '-n'"
            raise ValueError(msg)

    def flags(self) -> tuple[str, ...]:
        """Return the flags as Typer takes them, e.g. `("--python", "-p")`.

        Returns:
            The long flag, followed by the short flag if there is one.
        """
        return (self.flag,) if self.short is None else (self.flag, self.short)
