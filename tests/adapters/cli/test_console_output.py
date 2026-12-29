"""Tests for `mothership.adapters.cli.console_output`."""

import io

import pytest
from rich import console

from mothership.adapters.cli import console_output

pytestmark = pytest.mark.unit


def test_console_output_styles_and_streams() -> None:
    """Progress goes to stdout, problems and tool output to stderr, each with its mark."""
    # GIVEN output that writes to two captured streams
    stdout, stderr = io.StringIO(), io.StringIO()
    output = console_output.ConsoleOutput(
        console.Console(file=stdout), console.Console(file=stderr)
    )

    # WHEN printing one message of each kind
    output.info("hello")
    output.success("done")
    output.warning("careful")
    output.error("broken [tool.uv]")
    output.verbatim("[raw] text")

    # THEN progress went to stdout and problems to stderr, each with its mark
    assert stdout.getvalue() == "hello\n✓ done\n"
    assert stderr.getvalue() == "! careful\n✗ broken [tool.uv]\n[raw] text\n"
