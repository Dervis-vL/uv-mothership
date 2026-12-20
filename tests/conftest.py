"""Fixtures shared by every test, and the `--integration` option.

Every test is marked `unit` or `integration`, usually once per module with
`pytestmark`. Unit tests run in-process against the source tree and count towards
coverage; integration tests run the built wheel as a user would, and only run with
`--integration`.
"""

import pytest
from typer import testing

_KINDS = ("unit", "integration")
"""The marks of which every test carries exactly one."""


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add `--integration`, which runs the integration tests as well."""
    parser.addoption(
        "--integration",
        action="store_true",
        help="Also run the integration tests (they build and install the wheel).",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Require one kind of mark per test; skip integration tests without `--integration`.

    Raises:
        pytest.UsageError: If a test is marked neither `unit` nor `integration`, or both.
    """
    skip = pytest.mark.skip(reason="integration test: run with --integration")
    for item in items:
        kinds = [kind for kind in _KINDS if item.get_closest_marker(kind)]
        if len(kinds) != 1:
            msg = f"{item.nodeid}: mark it with exactly one of {', '.join(_KINDS)}"
            raise pytest.UsageError(msg)
        if kinds == ["integration"] and not config.getoption("--integration"):
            item.add_marker(skip)


@pytest.fixture
def runner() -> testing.CliRunner:
    """Run the CLI in-process and capture what it prints."""
    return testing.CliRunner()


@pytest.fixture(autouse=True)
def _isolated_git(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Run git with a known identity and no developer config (hooks, templates, aliases)."""
    home = tmp_path_factory.mktemp("home")
    (home / ".gitconfig").write_text(
        "[user]\n\tname = Ellen Ripley\n\temail = ripley@nostromo.test\n"
    )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("GIT_CONFIG_GLOBAL", raising=False)
