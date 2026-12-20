"""The hexagonal layer rules, enforced: dependencies point inward only."""

import ast
import pathlib

import pytest

import mothership

pytestmark = pytest.mark.unit

PACKAGE = pathlib.Path(mothership.__file__).parent

# Layer -> imports it must never make (prefix match).
FORBIDDEN = {
    "domain": ("mothership.application", "mothership.adapters", "mothership.factories"),
    "application": ("mothership.adapters", "mothership.factories"),
}
# Third-party and I/O modules that belong in adapters only.
INFRASTRUCTURE = ("typer", "rich", "jinja2", "subprocess", "shutil", "importlib.resources")
# Libraries for the terminal, allowed in the CLI adapter only.
TERMINAL = ("typer", "rich")


def _modules(folder: str) -> list[pathlib.Path]:
    """Return every module of one layer."""
    return sorted((PACKAGE / folder).rglob("*.py"))


def _imports(module: pathlib.Path) -> set[str]:
    """Return every module name a module imports."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def _matches(name: str, prefixes: tuple[str, ...]) -> bool:
    """Tell whether an import is one of `prefixes` or below one of them."""
    return any(name == prefix or name.startswith(prefix + ".") for prefix in prefixes)


@pytest.mark.parametrize("layer", ["domain", "application"])
def test_inner_layers_stay_pure(layer: str) -> None:
    """The domain and application layers never import outer layers or infrastructure."""
    # GIVEN the imports this layer must never make
    banned = FORBIDDEN[layer] + INFRASTRUCTURE

    # WHEN collecting the layer's imports that are banned
    violations = {
        f"{module.relative_to(PACKAGE)} imports {name}"
        for module in _modules(layer)
        for name in _imports(module)
        if _matches(name, banned)
    }

    # THEN there are none
    assert not violations


def test_only_the_cli_talks_to_the_terminal() -> None:
    """Only the CLI adapter imports the terminal libraries, Typer and Rich."""
    # GIVEN every module outside the CLI adapter
    outside_cli = [
        module
        for module in PACKAGE.rglob("*.py")
        if not module.is_relative_to(PACKAGE / "adapters" / "cli")
    ]

    # WHEN collecting their imports of Typer or Rich
    violations = {
        f"{module.relative_to(PACKAGE)} imports {name}"
        for module in outside_cli
        for name in _imports(module)
        if _matches(name, TERMINAL)
    }

    # THEN there are none
    assert not violations


def _module_name(module: pathlib.Path) -> str:
    """Turn a file under the package into its dotted module name."""
    parts = module.relative_to(PACKAGE.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _module_path(name: str) -> pathlib.Path:
    """Turn a dotted module name back into its file: a module or a package's `__init__.py`."""
    path = PACKAGE.parent.joinpath(*name.split("."))
    return path / "__init__.py" if path.is_dir() else path.with_suffix(".py")


def _imported_objects(module: pathlib.Path) -> set[str]:
    """Return the full name of everything a module imports, e.g. `a.b` for `from a import b`."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_no_package_is_imported_back_by_its_own_modules() -> None:
    """A module a package's `__init__.py` loads never imports that package (breaks < 3.14)."""
    # GIVEN every package, with the modules of its own that its __init__.py loads
    loads = {
        _module_name(init): {
            name for name in _imports(init) if name.startswith(_module_name(init) + ".")
        }
        for init in PACKAGE.rglob("__init__.py")
    }

    # WHEN collecting the loaded modules that import their package back
    violations = {
        f"{module} imports {package}"
        for package, modules in loads.items()
        for module in modules
        if package in _imported_objects(_module_path(module))
    }

    # THEN there are none
    assert not violations
