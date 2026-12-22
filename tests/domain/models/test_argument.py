"""Tests for `mothership.domain.models.argument`."""

import pytest

from mothership.domain.models import argument

pytestmark = pytest.mark.unit


def test_argument_defaults_to_required() -> None:
    """An argument without a default has an empty one, which means "required"."""
    # GIVEN an argument's name, label and help
    fields = {"name": "SHIP", "label": "Ship", "help": "The ship."}

    # WHEN building it without a default
    ship = argument.Argument(**fields)

    # THEN its default is empty
    assert ship.default == ""


@pytest.mark.parametrize("name", ["ship", "Ship", "SHIP-1", ""])
def test_malformed_names_are_rejected(name: str) -> None:
    """An argument name must be upper case, like `MEMBER`."""
    # GIVEN a malformed argument name: `name`

    # WHEN building an argument with it
    with pytest.raises(ValueError, match="not an argument name") as exc:
        argument.Argument(name=name, label="Ship", help="Ship.")

    # THEN the error quotes the name
    assert f"'{name}'" in str(exc.value)
