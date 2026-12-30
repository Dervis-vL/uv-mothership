# 🛸 uv-mothership

[![PyPI](https://img.shields.io/pypi/v/uv-mothership)](https://pypi.org/project/uv-mothership/)
[![Python versions](https://img.shields.io/pypi/pyversions/uv-mothership)](https://pypi.org/project/uv-mothership/)
[![Downloads](https://img.shields.io/pypi/dm/uv-mothership)](https://pypistats.org/packages/uv-mothership)
[![License: MIT](https://img.shields.io/pypi/l/uv-mothership)](LICENSE)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![ty](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json)](https://github.com/astral-sh/ty)
[![pytest](https://img.shields.io/badge/tested%20with-pytest-0A9EDC?logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![Coverage](https://img.shields.io/badge/coverage-100%25-brightgreen)](pyproject.toml)

**The mother of all monorepos.** Tooling for Python monorepos built on
[uv workspaces](https://docs.astral.sh/uv/concepts/projects/workspaces/): from the first
`init` to versioned releases, without a pile of hand-rolled scripts to maintain.

> Status: alpha. `init` and `new` exist so far; see the roadmap below.

## Quick start

```bash
uvx uv-mothership init pizza-map
cd pizza-map
```

`init` asks for a name, the workspace Python version, member directories and a coverage
threshold, then writes a workspace root and runs `git init` and `uv sync`. Skip the
questions with flags:

```bash
uvx uv-mothership init pizza-map -y -p 3.14 -g apps,libs,services
```

| Option | Default | |
| --- | --- | --- |
| `-n, --name` | directory name | normalised to `lower-kebab-case` |
| `-p, --python` | `3.14` | written to `.python-version`; new members default to it |
| `-g, --groups` | `apps,libs,services` | member directories, each becomes `<dir>/*` in the workspace |
| `--coverage` | `80` | `fail_under` for coverage |
| `-y, --yes` | | never prompt: flags, then defaults |
| `--no-git` / `--no-sync` | | skip `git init` / `uv sync` |

`init` never overwrites a file: if any file it would write already exists, it stops.

### What you get

```
pizza-map/
├── pyproject.toml     # workspace root: members, dev tools, [tool.mothership], pytest, coverage
├── README.md
├── .gitignore
├── .python-version
├── apps/.gitkeep
├── libs/.gitkeep
└── services/.gitkeep
```

The root `pyproject.toml` is a virtual workspace root: it has no `[project]` table, holds no
code and is never built. Project metadata (description, authors, `requires-python`) belongs
to the members. Until the first member exists, uv therefore warns
``No `requires-python` value found in the workspace. Defaulting to `>=3.14`.``: that is
expected, uses the version in `.python-version`, and stops once you add a member.

The root's `dev` dependency group holds `uv-mothership`, `pytest`, `pytest-env`,
`pytest-cov` and `bump-my-version`.

## Add a member

From anywhere inside the workspace:

```bash
uv run mother new libs/data-utils -d "Shared data helpers" --deploy wheel --dependents web
```

This creates `libs/data_utils/` (the directory is the module name, the distribution name
uses hyphens) with a `pyproject.toml`, `src/data_utils/`, a test, `CHANGELOG.md` and
`release_scope.env`, then runs `uv sync`. Without arguments, `new` asks for what it needs.

| Option | |
| --- | --- |
| `MEMBER` | `group/name`; a group the workspace does not cover yet is added to its members |
| `-d, --description` | one-line description |
| `--deploy` | how it ships: `wheel`, `image`, `bundle` (comma-separated), or `none` |
| `--dependents` | existing members that depend on the new one: they get it as a workspace dependency |
| `-t, --templates` | your own member template layers (default: `templates` in `[tool.mothership.new]`) |
| `-y, --yes` / `--no-sync` | never prompt / skip `uv sync` |

Everything else is derived: `requires-python` from `.python-version`, the author from git,
the changelog, scope file and tag name from `[tool.mothership.release]`.

The deploy kinds are recorded in the member's `pyproject.toml`
(`[tool.mothership] deploy = ["image"]`) and decide its template and classifiers:

| Kind | What ships | What `new` adds |
| --- | --- | --- |
| `none` | nothing on its own (e.g. a service used inside an app image) | `Private :: Do Not Upload` |
| `wheel` | a wheel for a package index | `Typing :: Typed` |
| `image` | a container image | a `Dockerfile`, `__main__.py`, `Private :: Do Not Upload` |
| `bundle` | its wheel plus its workspace dependencies (e.g. a Databricks job) | `Private :: Do Not Upload` |

Set a default per group in the root `pyproject.toml`:

```toml
[tool.mothership.groups]
apps = { deploy = ["image"] }
libs = { deploy = ["wheel"] }
```

A member template is a directory of layers: `member/` (the base), then `member-wheel/`,
`member-image/` and `member-bundle/` for what each deploy kind adds; any layer you leave
out is mothership's own. Files ending in `.jinja` (and all paths) are rendered with
variables such as `{{ name }}` and `{{ module }}`, other files are copied as they are. See
[docs/use-cases/new.md](docs/use-cases/new.md) for every variable and rule.

## Show the workspace

From anywhere inside the workspace:

```console
$ mother show

🛸 Workspace nostromo /home/ripley/nostromo
Python 3.14 · 3 members · 1 excluded

Groups and members
  apps/* (new members: image)
    scanner     -      image          apps/scanner
    web         1.2.0  image, bundle  apps/web
  libs/*
    data-utils  0.3.0  wheel          libs/data_utils
  services/*
    no members yet

Deployables
  wheel   data-utils
  image   scanner, web
  bundle  web

Excluded (in a group, but not installed, locked or checked)
  legacy-io   0.0.9  none           libs/legacy_io  (exclude: libs/legacy_*)
```

Each member shows its name, version (`-` if dynamic), deploy kinds and directory. To take
a member out of the workspace without deleting it, while it is not ready yet or about to
be removed, exclude it in the root `pyproject.toml`:

```toml
[tool.uv.workspace]
members = ["apps/*", "libs/*", "services/*"]
exclude = ["libs/legacy_io"]
```

uv then neither installs nor locks it, mothership leaves it out, and `show` lists it under
`Excluded`. A root `testpaths` still collects its tests, so add `--ignore=libs/legacy_io`
to the root pytest `addopts` until `mother test` runs tests per member. See
[docs/use-cases/show.md](docs/use-cases/show.md).

### A tool, not a library

uv-mothership is a command-line tool: add it as a dev dependency (`init` does) or run it
with `uvx`. Its Python modules are internal and can change in any release. The supported
interface is the `mother` / `uv-mothership` command and the `[tool.mothership]` config.

## Principles

- **uv workspaces, always.** Members are discovered from `[tool.uv.workspace]`, never listed twice.
- **Opinionated where it pays, open where it matters.** Versioning (bump-my-version,
  per-member changelogs and release scopes) and testing (pytest) are fixed. Type checkers,
  linters and other checks are your choice, configured in `[tool.mothership]`.
- **Never surprise the user.** No overwrites, no hidden network calls, clear next steps.

## Roadmap

- [x] `init`: create a workspace root
- [x] `new`: add a member (`CHANGELOG.md`, `release_scope.env`, `[tool.bumpversion]`)
- [x] `show`: groups, members with their versions, deployables and excluded projects
- [ ] `templates copy`: copy mothership's member templates into your project as a starting
  point for your own
- [ ] `changed` / `affected`: members changed since their last tag, plus dependents
- [ ] `version`: validate changelogs and scopes, bump affected members, tag
- [ ] `check`: run configured quality gates per member (`[tool.mothership.checks]`)
- [ ] `test`: per-member pytest with combined coverage
- [ ] Per-member test environments: each member's tests get the env vars from its own
  `pyproject.toml`, kept apart from other members', also when an IDE discovers and runs
  tests from the root (no dummy root `.env`)
- [ ] `build --locked`: member wheels whose `Requires-Dist` pins the versions in `uv.lock`
  instead of the ranges in `pyproject.toml`, so a deployable installs what was tested
- [ ] `hooks`: wire checks into prek / pre-commit
- [ ] `detach`: move a member into its own repository with its history
- [ ] `adopt`: move an existing repository into the mothership monorepo
- [ ] Documentation site: getting started, command pages, config reference

## Development

```bash
uv sync
just setup
just check   # format, lint, type check, tests (100% coverage)
just check --integration
```
