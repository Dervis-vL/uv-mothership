"""Tests for `mothership.domain.models.option`."""

import pytest

from mothership.domain.models import option

pytestmark = pytest.mark.unit


def test_flags_include_the_short_flag() -> None:
    """An option with a short flag offers both, long first, as Typer takes them."""
    # GIVEN an option with a long and a short flag
    hyperdrive = option.Option(
        flag="--hyperdrive", short="-H", label="Jump", help="Jump.", default=""
    )

    # WHEN asking for its flags
    flags = hyperdrive.flags()

    # THEN both come back, long first
    assert flags == ("--hyperdrive", "-H")


def test_flags_without_a_short_flag() -> None:
    """An option without a short flag offers only the long one."""
    # GIVEN an option with only a long flag
    cryosleep = option.Option(flag="--cryosleep", label="Sleep", help="Sleep.", default=0)

    # WHEN asking for its flags
    flags = cryosleep.flags()

    # THEN only the long one comes back
    assert flags == ("--cryosleep",)


@pytest.mark.parametrize("flag", ["name", "-name", "--Name", "--", "--two words"])
def test_malformed_long_flags_are_rejected(flag: str) -> None:
    """A long flag must be `--` followed by a lowercase name."""
    # GIVEN a malformed long flag: `flag`

    # WHEN building the option
    with pytest.raises(ValueError, match="is not a long flag") as exc:
        option.Option(flag=flag, label="Name", help="Name.", default="")

    # THEN the error quotes the bad flag
    assert flag in str(exc.value)


@pytest.mark.parametrize("short", ["n", "--n", "-nn", "-1", "-"])
def test_malformed_short_flags_are_rejected(short: str) -> None:
    """A short flag must be `-` followed by one letter."""
    # GIVEN a malformed short flag: `short`

    # WHEN building the option
    with pytest.raises(ValueError, match="is not a short flag") as exc:
        option.Option(flag="--name", short=short, label="Name", help="Name.", default="")

    # THEN the error quotes the bad flag
    assert short in str(exc.value)
