# `mother init`: create a workspace

Creates the root of a new uv workspace monorepo: a virtual root `pyproject.toml` with
mothership's config, the member directories, and optionally a git repository and a synced
environment. It is the first command a new user runs, so it works without installing
anything first:

```bash
uvx uv-mothership init pizza-map
```

## What a workspace needs, in practice

| Value | Where it comes from |
| --- | --- |
| directory | the argument; the current directory if left out; created if missing |
| name | `--name`, else the directory name, normalised (`Pizza_Map` -> `pizza-map`) |
| workspace Python | `--python`, default `3.14`; written to `.python-version` |
| member groups | `--groups`, default `apps,libs,services` |
| coverage threshold | `--coverage`, default `80` |
| uv version | the installed uv, written as `required-version` (left out if uv is missing) |
| mothership version | the running mothership, the minimum in the dev group |
| release settings | mothership's defaults, written to `[tool.mothership.release]` |

Description, authors and `requires-python` are not asked for: they belong to the members
(`mother new`, NEW-4).

---

## INIT-1: Create a workspace root

**Story.** As a Python developer starting a monorepo, I want one command to create a uv
workspace root set up for mothership, so that I can add members right away instead of
copying config from an older project.

**Acceptance criteria.**

- Given an empty or missing directory, when I run `init pizza-map` and accept the
  defaults, then `pizza-map/` gets `pyproject.toml`, `README.md`, `.gitignore`,
  `.python-version` and `apps/.gitkeep`, `libs/.gitkeep`, `services/.gitkeep`.
- Each group becomes a members glob (`"apps/*"`) in `[tool.uv.workspace]` and a pytest
  `testpaths` entry, so members added later are found by uv and by pytest.
- Interactively, I am asked for the name, Python version, groups and coverage threshold,
  each showing its default; an empty answer takes the default.
- Given a bad answer (an unsupported Python, a group like `Apps`, coverage `120`), then
  the reason is shown and the question is asked again.
- Before writing, I am asked to confirm; declining creates nothing.
- Afterwards I see every file created and the next steps: `cd` into the directory
  (unless it is the current one), `uv sync` unless it already ran, and the groups to add
  a first member to.

## INIT-2: Create a workspace without questions

**Story.** As a developer scripting a setup, or in CI, I want to give every choice as a
flag, so that `init` runs without prompting.

**Acceptance criteria.**

- Every question has a flag: `-n/--name`, `-p/--python`, `-g/--groups`, `--coverage`.
  A given flag is not asked for.
- With `-y/--yes`, nothing is asked, not even the confirmation: flags are used, then
  defaults.
- Given a bad flag value, then it stops at once with a usage error naming what is
  supported; nothing is written.
- Given `-y` in a directory whose name cannot be a project name (`!!!`), then it stops
  with a usage error pointing at `--name`.

## INIT-3: Get a virtual root with mothership's fixed core

**Story.** As a maintainer of a monorepo of deployables, I want a root that holds config
only, with the tools mothership relies on, so that no package is built from the root and
every member is set up the same way.

**Acceptance criteria.**

- The root `pyproject.toml` has no `[project]` table and no `[tool.uv] package = false`:
  it is a virtual workspace root, never built or published.
- Its `dev` dependency group holds `uv-mothership` (at least the running version),
  `bump-my-version`, `pytest`, `pytest-cov` and `pytest-env`.
- It configures pytest (`testpaths`, importlib import mode, strict markers, warnings as
  errors) and coverage (branch coverage, `fail_under` from `--coverage`).
- It has `[tool.mothership.release]` with the defaults written out (`scope-file`,
  `scope-variable`, `changelog`, `tag-format`), so they can be found and changed, and
  `[tool.mothership.groups]` and `[tool.mothership.new]` with examples commented out
  (NEW-5, NEW-7).
- Given uv is installed, `[tool.uv] required-version` is at least its version.

## INIT-4: Never overwrite anything

**Story.** As a user running `init` in the wrong place, or twice, I want it to refuse
rather than overwrite, so that I never lose a file.

**Acceptance criteria.**

- Given any file `init` would write already exists (a `pyproject.toml`, a
  `libs/.gitkeep`), then it stops before writing anything, listing every such file, and
  the existing files stay untouched.
- Given a file appears between the confirmation and the writing, then it still writes
  nothing.
- Other files in the directory (a `LICENSE`, an existing `.git`) do not stop it.

## INIT-5: Set up git and the environment, if possible

**Story.** As a new user, I want `init` to initialise git and sync the environment, but
not to fail if it cannot, so that the files I asked for are always there.

**Acceptance criteria.**

- After writing, `git init -b main` runs; given the directory is already inside a git
  repository, it is skipped without a message. `--no-git` skips it.
- After writing, `uv sync` runs in the new workspace. `--no-sync` skips it.
- Given git or uv is missing, or fails, then `init` still succeeds with a warning: a
  missing tool is named, a failure shows the tool's own error output, and the next steps
  still suggest `uv sync`.

**Notes.**

- These steps are optional because `init` must work from `uvx` on a fresh machine, and
  because a failed `uv sync` (no network) should not hide that the workspace is ready.
- Until the workspace has a member, uv warns ``No `requires-python` value found in the
  workspace. Defaulting to `>=3.14`.`` (the version in `.python-version`). That is
  expected: the virtual root has no `[project]` table to hold `requires-python` (INIT-3),
  and the warning stops at the first member, which gets one from `new` (NEW-4).
  `[tool.uv.dependency-groups] dev = { requires-python = ... }` does not silence it, so
  `init` leaves it.
