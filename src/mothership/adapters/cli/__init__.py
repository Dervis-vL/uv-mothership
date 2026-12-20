"""The driving adapter: the `mother` / `uv-mothership` command line.

This is the only package that imports Typer and Rich.
"""

from mothership.adapters.cli.app import MothershipCli, main

__all__ = ["MothershipCli", "main"]
