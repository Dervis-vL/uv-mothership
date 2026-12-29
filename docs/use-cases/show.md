# `mother show`: what the workspace is made of

Shows the workspace you are in: its groups, the members in each with their versions and
deploy kinds, the deployables per kind, and the projects that are in a group but excluded
from the workspace. Everything is read from the root `[tool.uv.workspace]` and
`[tool.mothership.groups]`, and from each member's `[project]` and `[tool.mothership]
deploy` (written by `mother new`, NEW-7), so no list is kept by hand. It replaces the
`just show` recipe of the reference monorepos, which listed members, modules and the
members with a `Dockerfile`.

```console
$ uv run mother show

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

## SHOW-1: See what the monorepo is made of

**Story.** As a mothership user, I want a single command showing me what my monorepo is
made of, its members and deployables, with basic metadata such as their versions, so that
I don't have to open every `pyproject.toml`.

**Acceptance criteria.**

- Given any directory inside a workspace, when I run `mother show`, then I see the
  workspace's name (its directory), root, Python version (`.python-version`) and how many
  members and excluded projects it has.
- Each `members` glob of `[tool.uv.workspace]` is listed in order, as a group, with the
  members it finds sorted by directory. A member that several globs match is listed under
  the first. A glob without members says `no members yet`.
- A group with a default in `[tool.mothership.groups]` shows it: `apps/* (new members:
  image)`.
- Each member is one row of aligned columns: distribution name, `[project].version`,
  deploy kinds, directory. A dynamic or missing version shows as `-`; a member without
  `[tool.mothership] deploy` as `none`.
- Given an empty `members` list, then it says so, naming `[tool.uv.workspace] members`.
- Given a directory outside any uv workspace, then it stops with an error that suggests
  `mother init`.
- Given a member whose `deploy` is not a list of known kinds, or a `pyproject.toml` that
  is not valid TOML, then it stops with an error naming the file.
- `show` only reads: it never writes or runs anything.

**Notes.**

- Rows are plain text, padded to columns, not a table with borders: directories stay
  copy-pasteable, and the output reads the same in a terminal and in a CI log.
- A directory the globs match without a `pyproject.toml`, or without a `[project].name`,
  is not listed: uv does not treat it as a member either.
- The roadmap called this `members`. It is `show` because it lists more than members.

## SHOW-2: See the deployables

**Story.** As a mothership user, I want the same command to show me which members ship,
and as what, so that I know what a release builds and publishes.

**Acceptance criteria.**

- Given members with deploy kinds, then a `Deployables` section lists each kind that has
  members (`wheel`, `image`, `bundle`, in that order) with their names.
- A member with several kinds (`image, bundle`) is listed under each of them.
- Kinds without members are left out. Given no member with a deploy kind, then the
  section says `none` and names `[tool.mothership] deploy`.

**Notes.**

- The reference monorepos found deployables by looking for a `Dockerfile`. mothership
  reads the recorded deploy kinds instead, so wheels and bundles are found too, and an
  image is an image even before its `Dockerfile` is written.

## SHOW-3: See what is not active

**Story.** As a mothership user, I want the same command to show me which projects in my
monorepo are not part of the workspace, so that I have a clear sense of what my quality
gates cover and what they don't (a member that is not ready yet, or about to be removed).

**Acceptance criteria.**

- Given `[tool.uv.workspace] exclude = ["libs/legacy_*"]` and a project in
  `libs/legacy_io`, then it is not counted or listed as a member, and an `Excluded`
  section lists it in the same columns, followed by the glob that excludes it:
  `(exclude: libs/legacy_*)`.
- Given no excluded projects, then the section says `none`.

**Notes.**

- To take a member out of the workspace without deleting it, add its directory (or a glob)
  to `[tool.uv.workspace] exclude` in the root `pyproject.toml`. uv then neither installs
  nor locks it, and mothership leaves it out: it is not offered as a dependent by `new`,
  and the planned `check`, `test` and `version` commands will skip it. A member that
  still depends on it needs a path source instead of `{ workspace = true }`.
- pytest is not yet aware of this: a root `testpaths = ["libs"]` still collects
  `libs/legacy_io/tests`, whose imports fail because the project is not installed. Until
  `mother test` runs tests per member, add `--ignore=libs/legacy_io` to the root pytest
  `addopts`.

## SHOW-4: List members for scripts

*Planned; not built yet.*

**Story.** As a CI pipeline, I want plain lists of members, so that I can loop over the
images to build or the wheels to publish without parsing the overview.

**Acceptance criteria.**

- Given `--deploy image` (or `wheel`, `bundle`, `none`), then only members deployed that
  way are listed.
- Given `--plain`, then each member is one line, its directory, without colour or
  headings, so `for m in $(mother show --plain --deploy wheel)` works.
