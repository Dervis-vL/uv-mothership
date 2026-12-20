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

> Status: alpha. Only `mothership init` exists so far; see the roadmap below.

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
to the members. Its `dev` dependency group holds `uv-mothership`, `pytest`, `pytest-env`,
`pytest-cov` and `bump-my-version`.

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
- [ ] `new`: scaffold a member (`CHANGELOG.md`, `release_scope.env`, `[tool.bumpversion]`)
- [ ] `members`: list members, modules and deployables
- [ ] `changed` / `affected`: members changed since their last tag, plus dependents
- [ ] `version`: validate changelogs and scopes, bump affected members, tag
- [ ] `check`: run configured quality gates per member (`[tool.mothership.checks]`)
- [ ] `test`: per-member pytest with combined coverage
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

## License

MIT
