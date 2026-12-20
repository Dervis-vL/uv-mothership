"""Tests for `mothership.domain.constants`."""

import collections

import pytest

from mothership.domain import constants

pytestmark = pytest.mark.unit


def test_short_flags_are_unique() -> None:
    """No two options share a short flag, so adding an option cannot shadow another."""
    # GIVEN the short flags of every option
    shorts = [opt.short for opt in constants.ALL_OPTIONS if opt.short is not None]

    # WHEN counting how often each one appears
    counts = collections.Counter(shorts)

    # THEN none appears twice
    assert [short for short, count in counts.items() if count > 1] == []


def test_long_flags_are_unique() -> None:
    """No two options share a long flag."""
    # GIVEN the long flags of every option
    flags = [opt.flag for opt in constants.ALL_OPTIONS]

    # WHEN removing the duplicates
    unique = set(flags)

    # THEN none were removed
    assert len(unique) == len(flags)
