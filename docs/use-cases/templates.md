# `mother templates`: start your own member templates

*Planned; not built yet. The command name is a proposal.*

`mother new` renders members from template layers (NEW-5): mothership's own, unless the
project has its own layer in its templates directory. Writing a layer from scratch means
knowing which files a member needs and which variables exist. This command copies
mothership's layers into the project as a starting point.

```bash
uv run mother templates copy                  # every layer: member/, member-image/
uv run mother templates copy member           # only the base layer
uv run mother templates list                  # which layers are yours, which mothership's
```

## TPL-1: Copy mothership's layers into my project

**Story.** As a maintainer, I want to copy mothership's member templates into my project,
so that I can change them (add a deptry config, another test layout) starting from files
that already work, instead of an empty directory.

**Acceptance criteria.**

- Given a workspace, when I run `mother templates copy`, then every layer mothership
  ships (`member/`, `member-image/`) is copied as is (`.jinja` files and `{{module}}`
  paths unrendered) into the project's templates directory: `--to DIR`, else
  `[tool.mothership.new] templates`, else `templates/` at the root.
- Given layer names (`mother templates copy member`), then only those layers are copied.
  Layers I leave out stay mothership's, and keep getting its updates.
- Given `[tool.mothership.new] templates` is not set, then it is set to the directory the
  layers were copied to, so `mother new` uses them right away.
- Given any file the copy would write exists, then it stops before copying anything.
- Given an unknown layer name, then it stops and names the layers there are.
- Given an interactive run, then I see every file before I confirm; `-y` never prompts.
- Afterwards, it lists the variables the templates can use (NEW-6) as a next step.

**Notes.**

- A copied layer is a fork: later improvements to mothership's layer don't reach it.
  That's why only the layers I name are copied, and why `copy` doesn't copy the empty
  layers (`member-wheel/`, `member-bundle/`) that mothership doesn't ship.

## TPL-2: See which layers are mine

**Story.** As a maintainer, I want to see which template layers `mother new` uses and
where each comes from, so that I know what a new member will look like before I add one.

**Acceptance criteria.**

- Given a workspace, when I run `mother templates list`, then I see every layer (`member`
  and one per deploy kind) with its source: the project's directory, mothership's own, or
  none (a deploy kind that adds no files).
- The variables a template can use are listed below the layers.
