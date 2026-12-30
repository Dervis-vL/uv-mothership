# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.4.0] - 2026-12-30

### Added

- `mother show`: see what the workspace you are in is made of: each group with its
  members (name, version, deploy kinds, directory), the deployables per kind, and the
  projects that `[tool.uv.workspace] exclude` takes out of the workspace, with the glob
  that does.

## [0.3.0] - 2026-12-29

### Added

- `mother new`: add a member to the workspace you are in, e.g.
  `mother new libs/data-utils`. It writes the member's `pyproject.toml` (with
  bump-my-version settings), source, test, `CHANGELOG.md` and `release_scope.env`, fills
  them in from the workspace (`.python-version`, `[tool.mothership.release]`, the git
  author), and runs `uv sync`. `--dependents` makes existing members depend on it, and a
  new group is added to the workspace members, after you confirm it (a typo in the group
  asks for the member again).
- `mother new --deploy`: say how a member ships (`wheel`, `image`, `bundle` or `none`).
  The kinds are recorded in the member's `[tool.mothership] deploy` and set its
  classifiers (`Private :: Do Not Upload` for anything that is not a wheel). An `image`
  member gets a `Dockerfile` and a `__main__.py`, and adding a member reminds you which
  Dockerfiles to update. Defaults per group come from `[tool.mothership.groups]`, whose
  keys must be valid group directory names (`apps`, not `Apps`).
- `mother new --templates` or `[tool.mothership.new] templates`: your own member
  template layers (`member/`, `member-wheel/`, `member-image/`, `member-bundle/`); any
  layer you leave out is mothership's own.
- `mother init`: the root `pyproject.toml` has `[tool.mothership.groups]` and
  `[tool.mothership.new]` tables, with examples commented out.

### Fixed

- CI pipeline and documentation.
- Error messages that contain square brackets (`[tool.uv.workspace]`) are printed in
  full instead of losing the bracketed text. The same goes for `--help`, which lost
  `[tool.mothership.groups]` and `[tool.mothership.new]`.

## [0.2.0] - 2026-12-21

### Changed

- `mothership init`: the workspace root is now a virtual workspace, without a `[project]`
  table and without `[tool.uv] package = false`. Description, authors and
  `requires-python` belong to the members.
- `mothership init`: `--python` is the workspace Python version (written to
  `.python-version`), no longer a root `requires-python`.
- `mothership init`: an unusable directory name with `--yes` is reported as a bad
  `--name` instead of crashing.
- `mothership init`: after a failed `uv sync`, the next steps still suggest `uv sync`,
  and a missing git is reported as such.
- Internal: rebuilt on a hexagonal architecture (domain, application, adapters). Python
  import paths have changed; the `mother` and `uv-mothership` commands have not.

### Removed

- `mothership init`: the `--description` option and prompt.
- The `py.typed` marker and the `Typing :: Typed` classifier: uv-mothership is a
  command-line tool, and its Python modules are not a public API.

## [0.1.0] - 2026-12-13

### Added

- `mothership init`: create a uv workspace root with prompts or flags.

### Fixed

- `mothership init`: long paths in the output (such as the `cd <dir>` next step) are no
  longer split across lines at 80 columns, so they can be copy-pasted.
