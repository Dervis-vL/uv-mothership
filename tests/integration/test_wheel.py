"""Integration tests: the built wheel, installed in its own venv, used as a user would.

The wheel is built and installed once per run, under pytest's temporary directories, so
pytest cleans up: a passing run leaves nothing behind, a failed run keeps its directories
for inspection (`tmp_path_retention_policy = "failed"`).
"""

import dataclasses
import os
import pathlib
import subprocess
import sys
import tomllib

import pytest

pytestmark = pytest.mark.integration

PROJECT_ROOT = pathlib.Path(__file__).parents[2]
"""The repository root, where `pyproject.toml` lives."""


@dataclasses.dataclass(frozen=True, slots=True)
class InstalledMother:
    """The wheel installed in its own venv, run the way a user runs it.

    Attributes:
        venv: The venv the wheel is installed in.
    """

    venv: pathlib.Path

    @property
    def bin_dir(self) -> pathlib.Path:
        """The venv's directory of executables."""
        return self.venv / ("Scripts" if os.name == "nt" else "bin")

    def run(self, program: str, *args: str, cwd: pathlib.Path) -> subprocess.CompletedProcess[str]:
        """Run one of the venv's executables, e.g. `mother`, and capture its output.

        Args:
            program: The executable's name in the venv.
            *args: Its arguments.
            cwd: The directory to run it in.

        Returns:
            The finished process; a failing exit code does not raise.
        """
        return subprocess.run(
            [str(self.bin_dir / program), *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )


@pytest.fixture(scope="session")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """Build the wheel from the source tree, once per test run."""
    out_dir = tmp_path_factory.mktemp("dist")
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(out_dir), str(PROJECT_ROOT)],
        check=True,
        capture_output=True,
    )
    (built,) = out_dir.glob("*.whl")
    return built


@pytest.fixture(scope="session")
def mother(wheel: pathlib.Path, tmp_path_factory: pytest.TempPathFactory) -> InstalledMother:
    """Install the wheel in a fresh venv on the running Python, once per test run."""
    venv = tmp_path_factory.mktemp("venv")
    subprocess.run(
        ["uv", "venv", "--python", sys.executable, str(venv)], check=True, capture_output=True
    )
    subprocess.run(
        ["uv", "pip", "install", "--python", str(venv), str(wheel)],
        check=True,
        capture_output=True,
    )
    return InstalledMother(venv)


PLANNED_FILES = [
    ".gitignore",
    ".python-version",
    "README.md",
    "apps/.gitkeep",
    "libs/.gitkeep",
    "pyproject.toml",
    "services/.gitkeep",
]
"""The files `mother init` writes with the default member directories."""


def _files(root: pathlib.Path) -> list[str]:
    """List the files under a directory, relative and sorted, skipping `.git`."""
    return sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    )


class TestInstalledWheel:
    """The wheel works once installed: entry points, packaged templates and `init`."""

    def test_runs_from_the_installed_wheel(
        self, mother: InstalledMother, tmp_path: pathlib.Path
    ) -> None:
        """The package is imported from the venv, not from the source tree."""
        # GIVEN the wheel installed in its own venv

        # WHEN asking its Python where mothership is imported from
        result = mother.run(
            "python", "-c", "import mothership; print(mothership.__file__)", cwd=tmp_path
        )

        # THEN it comes from the venv
        assert result.returncode == 0, result.stderr
        assert pathlib.Path(result.stdout.strip()).is_relative_to(mother.venv)

    @pytest.mark.parametrize("program", ["mother", "uv-mothership"])
    def test_entry_points_report_the_project_version(
        self, mother: InstalledMother, tmp_path: pathlib.Path, program: str
    ) -> None:
        """Both entry points run and report the version from `pyproject.toml`."""
        # GIVEN an entry point: `program`
        pyproject = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text())
        version = pyproject["project"]["version"]

        # WHEN asking it for the version
        result = mother.run(program, "--version", cwd=tmp_path)

        # THEN it matches the version in pyproject.toml
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == f"uv-mothership {version}"

    def test_runs_as_a_module(self, mother: InstalledMother, tmp_path: pathlib.Path) -> None:
        """`python -m mothership` runs the CLI."""
        # GIVEN the wheel installed in its own venv

        # WHEN running the package with python -m
        result = mother.run("python", "-m", "mothership", "--version", cwd=tmp_path)

        # THEN it prints the version
        assert result.returncode == 0, result.stderr
        assert result.stdout.startswith("uv-mothership ")

    def test_init_writes_the_workspace(
        self, mother: InstalledMother, tmp_path: pathlib.Path
    ) -> None:
        """`init` renders every template from inside the wheel and writes the workspace."""
        # GIVEN an empty directory
        workspace = tmp_path / "nostromo"

        # WHEN running init there without git or sync
        result = mother.run(
            "mother", "init", str(workspace), "-y", "--no-git", "--no-sync", cwd=tmp_path
        )

        # THEN every planned file is written with the default groups
        assert result.returncode == 0, result.stderr
        assert _files(workspace) == PLANNED_FILES
        toml = tomllib.loads((workspace / "pyproject.toml").read_text())
        assert toml["tool"]["uv"]["workspace"]["members"] == ["apps/*", "libs/*", "services/*"]

    def test_init_creates_a_git_repository(
        self, mother: InstalledMother, tmp_path: pathlib.Path
    ) -> None:
        """`init` runs `git init` in a directory that is not yet in a repository."""
        # GIVEN an empty directory outside any repository
        workspace = tmp_path / "sulaco"

        # WHEN running init there without sync
        result = mother.run("mother", "init", str(workspace), "-y", "--no-sync", cwd=tmp_path)

        # THEN the folder is now a git repository
        assert result.returncode == 0, result.stderr
        assert (workspace / ".git").is_dir()

    def test_init_never_overwrites(self, mother: InstalledMother, tmp_path: pathlib.Path) -> None:
        """`init` stops with exit code 1 and writes nothing if a planned file exists."""
        # GIVEN a directory that already has a pyproject.toml
        workspace = tmp_path / "hadleys-hope"
        workspace.mkdir()
        (workspace / "pyproject.toml").write_text("# Weyland-Yutani property\n")

        # WHEN running init there
        result = mother.run(
            "mother", "init", str(workspace), "-y", "--no-git", "--no-sync", cwd=tmp_path
        )

        # THEN it refuses and leaves the file untouched
        assert result.returncode == 1
        assert _files(workspace) == ["pyproject.toml"]
        assert (workspace / "pyproject.toml").read_text() == "# Weyland-Yutani property\n"

    def test_new_adds_a_member(self, mother: InstalledMother, tmp_path: pathlib.Path) -> None:
        """`new` renders the member template from inside the wheel into a workspace."""
        # GIVEN a workspace made by init
        workspace = tmp_path / "nostromo"
        init = mother.run(
            "mother", "init", str(workspace), "-y", "--no-git", "--no-sync", cwd=tmp_path
        )
        assert init.returncode == 0, init.stderr

        # WHEN adding a member from inside the workspace
        result = mother.run("mother", "new", "libs/data-utils", "-y", "--no-sync", cwd=workspace)

        # THEN every member file is written
        assert result.returncode == 0, result.stderr
        assert _files(workspace / "libs" / "data_utils") == [
            "CHANGELOG.md",
            "README.md",
            "pyproject.toml",
            "release_scope.env",
            "src/data_utils/__init__.py",
            "src/data_utils/py.typed",
            "tests/test_data_utils.py",
        ]

    def test_new_adds_an_image_member(
        self, mother: InstalledMother, tmp_path: pathlib.Path
    ) -> None:
        """`new --deploy image` adds mothership's image layer from inside the wheel."""
        # GIVEN a workspace made by init
        workspace = tmp_path / "sulaco"
        init = mother.run(
            "mother", "init", str(workspace), "-y", "--no-git", "--no-sync", cwd=tmp_path
        )
        assert init.returncode == 0, init.stderr

        # WHEN adding an image member
        result = mother.run(
            "mother", "new", "apps/web", "--deploy", "image", "-y", "--no-sync", cwd=workspace
        )

        # THEN it has a Dockerfile and an entry point, and records that it is an image
        assert result.returncode == 0, result.stderr
        files = _files(workspace / "apps" / "web")
        assert {"Dockerfile", "src/web/__main__.py", "tests/test_web_main.py"} <= set(files)
        toml = tomllib.loads((workspace / "apps" / "web" / "pyproject.toml").read_text())
        assert toml["tool"]["mothership"]["deploy"] == ["image"]

    def test_show_lists_the_workspace(
        self, mother: InstalledMother, tmp_path: pathlib.Path
    ) -> None:
        """`show` lists the members and deployables of a workspace made by the wheel."""
        # GIVEN a workspace made by init, with an image member
        workspace = tmp_path / "sulaco"
        init = mother.run(
            "mother", "init", str(workspace), "-y", "--no-git", "--no-sync", cwd=tmp_path
        )
        assert init.returncode == 0, init.stderr
        new = mother.run(
            "mother", "new", "apps/web", "--deploy", "image", "-y", "--no-sync", cwd=workspace
        )
        assert new.returncode == 0, new.stderr

        # WHEN showing the workspace
        result = mother.run("mother", "show", cwd=workspace)

        # THEN web is listed as a member and as an image
        assert result.returncode == 0, result.stderr
        assert "web  0.0.0  image  apps/web" in result.stdout
        assert "  image  web\n" in result.stdout
