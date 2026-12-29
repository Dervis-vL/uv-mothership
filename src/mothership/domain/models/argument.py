"""One CLI argument: everything needed to declare it and prompt for it."""

import dataclasses
import re
from typing import ClassVar


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Argument:
    """A positional CLI argument's name, help text, prompt label and default.

    Attributes:
        name: The name shown in usage and errors, e.g. `MEMBER`.
        label: The prompt text, used when the argument is left out.
        help: The help text shown by `--help`.
        default: The value used when the user gives none; empty means "required".
    """

    name: str
    label: str
    help: str
    default: str = ""

    _NAME: ClassVar[re.Pattern[str]] = re.compile(r"[A-Z][A-Z_]*")

    def __post_init__(self) -> None:
        """Reject a malformed name; a programming error, not user input.

        Raises:
            ValueError: If `name` is not upper case, like `MEMBER`.
        """
        if not self._NAME.fullmatch(self.name):
            msg = f"'{self.name}' is not an argument name like 'MEMBER'"
            raise ValueError(msg)
