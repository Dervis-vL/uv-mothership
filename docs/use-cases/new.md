# `mother new`: add a member

Adds a member to an existing uv workspace: a package directory with its own
`pyproject.toml`, source, tests, changelog and release scope, wired into the workspace.

```bash
uv run mother new libs/data-utils -d "Shared data helpers" --dependents web,api
```

## What a member needs, in practice

The first draft of these use cases assumed a member needs a lot of input. In practice
almost everything can be derived, so `new` asks for very little:

| Value | Where it comes from |
| --- | --- |
| group and name | the one argument, `group/name` (`libs/data-utils`) |
| module name and directory | the name with underscores: `data_utils`, in `libs/data_utils/` |
| `requires-python` | the workspace's `.python-version` (`>=3.14`) |
| authors | `git config user.name` / `user.email`; left out if not set |
| version | `0.0.0`, with `RELEASE=minor`, so the first release is `0.1.0` |
| changelog, scope file, tag name | `[tool.mothership.release]` in the root `pyproject.toml` |
| build backend | `uv_build`, pinned to the installed uv's minor version |
| classifiers | the Python version, plus `Typing :: Typed` for a wheel or `Private :: Do Not Upload` otherwise |
| deploy kinds | a question; the default comes from the group (`[tool.mothership.groups]`) |
| description | a question; asked only if the template uses it |
| dependents | a question, asked only if the workspace already has members |

The *role* of a member (lib, app, service) is not a concept of its own: the group says
where it lives, and its deploy kinds (NEW-7) say what ships. The template follows from
those.

---

## NEW-1: Add a member to an existing group

**Story.** As a maintainer of a uv workspace monorepo, I want to add a new member to my
`libs` directory, which `[tool.uv.workspace].members` already covers, so that I can add a
library that apps in `apps/` can depend on.

**Acceptance criteria.**

- Given a workspace whose members include `libs/*`, when I run
  `mother new libs/data-utils`, then `libs/data_utils/` is created with `pyproject.toml`,
  `README.md`, `CHANGELOG.md`, `release_scope.env`, `src/data_utils/__init__.py` and
  `tests/test_data_utils.py`, and the root `pyproject.toml` is left unchanged.
- Given any directory inside the workspace, when I run `new` there, then the member is
  created relative to the workspace root, not the current directory.
- Given a directory outside any uv workspace, when I run `new`, then it stops with an error
  that suggests `mother init`.
- Given a member named `data-utils` already exists, when I add `libs/data-utils` (or
  `libs/data_utils`), then it stops: names are unique in a workspace.
- Given any file `new` would write already exists, then it stops before writing anything.
- Given a name that cannot be a Python module (`libs/3d-tools`, `libs/class`), then it is
  rejected with a reason; at a prompt, it is asked again.
- Given the plan, when I run interactively, then I see every file and edit before I
  confirm; `-y` never prompts.
- After writing, `uv sync` runs (skip with `--no-sync`); a missing or failing uv is a
  warning with the next step, not an error, because the files are already written.

**Notes.**

- The argument is a path, `group/name`, like `uv init libs/data-utils`. Nested groups
  (`libs/data/utils`) are not supported yet.
- The member's directory is the module name (`data_utils`) and its distribution name uses
  hyphens (`data-utils`), as the workspace README written by `init` promises.

## NEW-2: Wire the members that depend on it

**Story.** As a maintainer, I want to say which existing members depend on the new member
when I create it, so that their `pyproject.toml` gets the dependency, resolved from the
workspace.

**Acceptance criteria.**

- Given members `web` and `api`, when I run `new libs/data-utils --dependents web,api`,
  then both get `"data-utils"` in `[project].dependencies` and
  `data-utils = { workspace = true }` in `[tool.uv.sources]`, with the rest of their file
  (comments, order, formatting) untouched.
- Given an unknown name in `--dependents`, then it stops before writing, naming the
  members that exist; at the prompt, it is asked again.
- Given an interactive run in a workspace with members, then I am shown the existing
  members and asked for the dependents (blank for none); in an empty workspace the
  question is skipped.
- Dependents may be given by distribution name (`data-utils`) or directory name
  (`data_utils`); both are normalised.

**Notes.**

- mothership edits the TOML itself (with `tomlkit`, which preserves formatting) instead of
  running `uv add`: it works offline, the edits are part of the plan you confirm, and the
  final `uv sync` updates the lock file once.

## NEW-3: Add a member to a new group

**Story.** As a maintainer, I want to create a member in a group directory that
`[tool.uv.workspace].members` does not cover yet, so that the directory is created and
added to the root `pyproject.toml`.

**Acceptance criteria.**

- Given members `["apps/*", "libs/*", "services/*"]`, when I run `new tools/codegen`, then
  `tools/codegen/` is created and `"tools/*"` is appended to the members list.
- Given the root `[tool.pytest]` has `testpaths` (as `init` writes it), then `"tools"` is
  appended there too, so the new member's tests run with the rest.
- Given a path the workspace's `exclude` list matches, then it stops: the member would not
  be part of the workspace.
- Given an interactive run, when the member's group is new (from the argument or the
  prompt), then I am asked `'tools' is a new group: create tools/ and add tools/* to the
  members? [y/N]` before anything else. No, the default, asks for the member again, so a
  typo (`apss/web`) costs one retry instead of all my answers. `-y` creates the group
  without asking.
- The plan shown before confirming lists these edits to the root `pyproject.toml`.

## NEW-4: Use mothership's default template and the project's config

**Story.** As a maintainer, I want new members to follow mothership's default template,
filled in from my project's current configuration, so that every member is ready for
mothership's versioning and testing from the start.

**Acceptance criteria.**

- The member's `pyproject.toml` has `[project]` (name, version `0.0.0`, description,
  `readme`, `requires-python` from `.python-version`, authors from git, no dependencies),
  a `uv_build` `[build-system]` and a `[tool.bumpversion]` that bumps its version and
  moves the changelog's `[Unreleased]` entries into a version section.
- The changelog and scope file use the names and variable in
  `[tool.mothership.release]`; the bump-my-version `tag_name` follows its `tag-format`
  (`{name}/v{version}` gives `data-utils/v{new_version}`). Without that table, the
  defaults that `init` writes are used.
- The changelog starts with an `[Unreleased]` entry and the scope file with
  `RELEASE=minor`, so the new member passes the release checks as it is.
- The generated test passes under the workspace's pytest settings.

## NEW-5: Use my own template, as plain files

**Story.** As a maintainer, I want to create members from a template directory in my own
project, so that new members follow my team's conventions.

**Acceptance criteria.**

- The templates directory comes from `--templates DIR`, else from
  `[tool.mothership.new] templates` (relative to the workspace root). It holds layers:
  `member/` (the base) and `member-wheel/`, `member-image/`, `member-bundle/` (what each
  deploy kind adds, NEW-7). Each layer it does not have is mothership's own, so a project
  can replace only the Dockerfile layer, or only the base.
- Layers are rendered in order (base, then each deploy kind) into one member; a file of a
  later layer replaces the same file of an earlier one.
- Files are copied as they are; only files ending in `.jinja` are rendered (and lose the
  suffix), so a template may contain `${{ github.token }}` and similar text safely. A file
  name starting with `dot-` becomes a dotfile (`dot-gitignore` -> `.gitignore`).
- Given the template has no `CHANGELOG.md` or `release_scope.env`, then mothership adds
  its own: they are part of the fixed core every member has.
- Given the template has no `pyproject.toml`, or its `pyproject.toml` does not set
  `[project].name` to the new member's name, then it stops before writing, saying what to
  change.
- Given the templates directory does not exist, then it stops with its path.

**Notes.**

- *Changed from the first draft*, which asked for templates with no variables at all. Such
  a template gives every member the same name and package directory, so it can never make
  a second working member. The useful part of that wish is kept: plain files need no Jinja,
  and only the name (`{{ name }}`) and package directory (`src/{{ module }}`) must vary.

## NEW-6: Use my own template with mothership's variables

**Story.** As a maintainer, I want my template to use the variables mothership documents,
so that it is filled in like the default one, and I am only asked for what my template
uses.

**Acceptance criteria.**

- Paths and `.jinja` files can use these variables:

  | Variable | Example |
  | --- | --- |
  | `name` | `data-utils` |
  | `module` | `data_utils` |
  | `group` | `libs` |
  | `description` | `Shared data helpers` (may be empty) |
  | `python` | `3.14` |
  | `author_name`, `author_email` | from git; empty if not set |
  | `version` | `0.0.0` |
  | `build_backend` | `uv_build>=0.13.15,<0.14` |
  | `changelog`, `scope_file`, `scope_variable` | from `[tool.mothership.release]` |
  | `tag_name` | `data-utils/v{new_version}` |

  | `uv_version` | `0.13.15` (empty if unknown) |
  | `deploy` | `["image"]` (a list; empty for none) |
  | `classifiers` | `["Private :: Do Not Upload", "Programming Language :: Python :: 3", ...]` |
  | `members` | `["apps/web", "libs/data_utils"]`: every member's directory, the new one included |

  and the `toml` filter, which quotes a value as a TOML string (Jinja's own `tojson`
  writes a list as TOML too: `deploy = {{ deploy | tojson }}`).
- Given a template that does not use `description`, then I am not asked for one.
- Given a template that uses a variable mothership does not know, or has a Jinja syntax
  error, then it stops before asking anything, naming the variable (or file and line) and
  listing the known variables.

**Notes.**

- *Changed from the first draft*: only `description` is ever asked for. Every other
  variable is derived (see the table at the top), so "prompt only for the variables the
  template uses" comes down to that one question.
- Custom variables of your own (asked by mothership) are left out until there is a need.

## NEW-7: Say how the member is deployed

**Story.** As a maintainer, I want to say which kinds of deployable a new member is, so
that it gets the right files (a `Dockerfile` for an image) and the right classifiers, and
so that mothership knows later what to build and publish (`mother show`, SHOW-1).

**Acceptance criteria.**

- `--deploy` takes any of these kinds, comma-separated, or `none`:

  | Kind | What ships | Typical group |
  | --- | --- | --- |
  | `none` | nothing on its own: used inside other members (a service in an app image) | `services` |
  | `wheel` | a wheel published to a package index | `libs` |
  | `image` | a container image built from the member's `Dockerfile` | `apps` |
  | `bundle` | the member's wheel and its workspace dependencies, shipped together (e.g. a Databricks job) | `apps` |

  `none` cannot be combined with a kind; an unknown kind is rejected, naming the kinds.
- Given `[tool.mothership.groups] apps = { deploy = ["image"] }` in the root
  `pyproject.toml`, when I add `apps/web` without `--deploy`, then it is an image; at the
  prompt, that is the default. A group without an entry defaults to `none`.
- The member records its kinds in its own `pyproject.toml`:
  `[tool.mothership] deploy = ["image"]`. mothership writes this even when the project's
  base template leaves it out; given a template that writes other kinds, it stops before
  writing.
- Given `wheel`, the member gets `Typing :: Typed`. Given any other kinds, it gets
  `Private :: Do Not Upload`, so PyPI refuses it if it is uploaded by mistake.
- Given `image`, the member also gets a `Dockerfile` (built from the workspace root),
  `src/<module>/__main__.py` as the container's entry point, and a test for it. The
  `Dockerfile` copies every member's `pyproject.toml`, because `uv sync --locked` needs
  the whole workspace.
- Given members that are already images, when I add any member, then the report reminds
  me to add the new member to each image's `Dockerfile`, with the lines to paste (and its
  `src` line too when that image depends on the new member).

**Notes.**

- The `wheel` and `bundle` kinds have no files of their own yet: they set classifiers and
  the recorded kinds, which `show`, `build` and `deploy` will use. A project can add a
  `member-wheel/` or `member-bundle/` layer of its own (NEW-5).
- mothership does not edit existing Dockerfiles: they are the user's files, often changed
  by hand. The reminder says what to add instead.
- The bundled `Dockerfile` is a first version, taken from a reference monorepo; it will
  change as `build` takes shape.
- Dropped: a wheel's `[project.urls] Repository`, guessed from the git remote `origin`.
  The guess goes wrong for some remotes (an SSH remote on a custom port, Azure DevOps),
  it would publish a private repository's address in a wheel's metadata, and it points
  at the repository, not the member. Put `[project.urls]` in your own `member/` layer
  (NEW-5) to have it.
