"""Tests for `mothership.adapters.clients.uv_client`, against the real uv where cheap."""

import pathlib

import pytest

from mothership.adapters.clients import process_runner, uv_client

pytestmark = pytest.mark.unit


class Answers(process_runner.ProcessRunner):
    """A runner whose `output` always gives one chosen answer."""

    def __init__(self, answer: str | None) -> None:
        """Choose the answer; None plays a missing tool."""
        self.answer = answer

    def output(self, *args: str, cwd: pathlib.Path | None = None) -> str | None:  # noqa: ARG002
        """Return the chosen answer for any command."""
        return self.answer


def test_version_is_parsed() -> None:
    """The real uv reports a `major.minor.patch` version."""
    # GIVEN the real uv
    uv = uv_client.UvClient(process_runner.ProcessRunner())

    # WHEN asking for its version
    version = uv.version()

    # THEN it is a major.minor.patch number
    assert version is not None
    assert version.count(".") == 2


@pytest.mark.parametrize("answer", ["uv (dev build)", None])
def test_version_without_a_number_or_without_uv(answer: str | None) -> None:
    """No version number in the output, or no uv at all, means an unknown version."""
    # GIVEN uv prints no version number, or is not installed (None)
    uv = uv_client.UvClient(Answers(answer))

    # WHEN asking for its version
    version = uv.version()

    # THEN there is none
    assert version is None


def test_sync_reports_failure(tmp_path: pathlib.Path) -> None:
    """A failing `uv sync` is returned with its error output, not raised."""
    # GIVEN a directory without a pyproject.toml
    uv = uv_client.UvClient(process_runner.ProcessRunner())

    # WHEN running uv sync there
    result = uv.sync(tmp_path)

    # THEN it failed and uv explained why
    assert not result.ok
    assert result.stderr
