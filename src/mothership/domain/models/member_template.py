"""The template a new member is rendered from."""

import dataclasses
import pathlib

from mothership.domain import enums

type Layer = enums.TemplateKind | pathlib.Path
"""One layer of a member template: mothership's own, or a directory of the project's."""


@dataclasses.dataclass(frozen=True, slots=True)
class MemberTemplate:
    """A member template, checked: every variable its layers use is one mothership knows.

    A member is rendered from its layers in order, a later file replacing an earlier one
    with the same path: the base (`member`), then one layer per deploy kind that has one
    (`member-image`).

    Attributes:
        layers: The layers, base first.
        variables: The template variables they use.
    """

    layers: tuple[Layer, ...]
    variables: frozenset[str]

    @property
    def own_base(self) -> bool:
        """Whether the base layer is mothership's own (so it has the release files)."""
        return self.layers[0] is enums.TemplateKind.MEMBER

    def uses(self, variable: str) -> bool:
        """Tell whether the template uses a variable, e.g. to skip asking for it.

        Args:
            variable: The variable's name, e.g. `description`.

        Returns:
            True if a path or file of any layer uses it.
        """
        return variable in self.variables
