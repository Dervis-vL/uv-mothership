# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed

- CI pipeline and documentation.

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
