# `mother show`: list the workspace

*Planned (roadmap item 2, `members`); not built yet.*

Lists the workspace's members, their modules and how each is deployed, read from
`[tool.uv.workspace]` and each member's `[tool.mothership] deploy` (written by `mother new`,
NEW-7). It replaces the hand-kept lists and the `just show` recipe of the reference
monorepos.

```bash
uv run mother show
uv run mother show --deploy image
```

## SHOW-1: List members, modules and deployables

**Story.** As a maintainer, or as a CI pipeline, I want to list the workspace's members,
their modules and which of them ship as what, so that I (and scripts) never keep that
list by hand.

**Acceptance criteria.**

- Given a workspace, when I run `mother show`, then I see every member with its
  directory, distribution name, module and deploy kinds, in the order of the members
  globs.
- Given `--deploy image` (or `wheel`, `bundle`, `none`), then only members deployed that
  way are listed, so a pipeline can loop over the images to build.
- Given output that is not a terminal (a pipe, CI), or `--plain`, then each member is one
  line of plain text without colour or table borders, so `for m in $(mother show --plain
  --deploy wheel)` works.
- Given a member without `[tool.mothership] deploy`, then it is listed as `none`.
- Given a member whose `deploy` holds an unknown kind, then it stops with an error naming
  the member's `pyproject.toml`.
- Given a directory matched by the members globs that has no `pyproject.toml`, then it is
  not listed (uv does not treat it as a member either).

**Notes.**

- The roadmap calls this `members`; `show` is the working name. Settle the name, and the
  exact output columns, before building it.
- `affected` (roadmap item 3) will reuse this: the members changed since their last tag,
  with their dependents.
