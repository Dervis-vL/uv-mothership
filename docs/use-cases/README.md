# Use cases

One file per feature (`new.md` for `mother new`, ...). A feature starts here: its use cases
are agreed before it is built, and updated whenever its behaviour changes, so this folder
always describes what mothership does and why.

Each use case has:

- an id (`NEW-1`), which commit messages, tests and issues can refer to;
- a story: *As a ..., I want ..., so that ...*;
- acceptance criteria, written as *Given / When / Then*, like the tests that prove them;
- notes, for decisions and for what was left out on purpose.

When a use case changes, edit it in place and record the reason under its notes; git
keeps the history. A use case that is dropped stays listed, marked *Dropped*, with the
reason.

| Feature | File |
| --- | --- |
| `mother init`: create a workspace | [init.md](init.md) |
| `mother new`: add a member | [new.md](new.md) |
| `mother show`: what the workspace is made of | [show.md](show.md) |
| `mother templates`: start your own member templates (planned) | [templates.md](templates.md) |
