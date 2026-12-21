# Contributing

Thanks for wanting to help the mothership. For now, contributions come in as **issues**:
bug reports and feature requests. Pull requests from outside the project are not
accepted yet and will be closed; this may open up later.

## Report a bug or request a feature

Open a [new issue](../../issues/new/choose) and pick a form:

- **Bug report**: what you ran, what happened and what you expected, with the output of
  `mother --version`, `python --version` and `uv --version`. A short command sequence that reproduces it, from
  an empty directory, helps most.
- **Feature request**: the problem you are trying to solve first, then the command or
  option you have in mind.

Please search the [existing issues](../../issues) first. **Security problems** do not
belong in a public issue: use *Report a vulnerability* in the repository's Security tab.

## What happens with your issue

1. **Triage.** New issues get the label `needs triage`. The maintainer reads every one,
   may ask questions, and then labels it `accepted`, or closes it with the reason.
2. **Work.** An accepted issue gets its own branch from `dev`, named after it (e.g.
   `42-members-command`, as GitHub's *Create a branch* on the issue makes it), and a pull
   request into `dev` that says `Closes #42`.
3. **Dev build.** Once merged, the change is in the next dev version, published as a
   GitHub pre-release, so you can try it before the release:
   `uvx --from <wheel URL> mother --version`.
4. **Release.** The issue closes when the release that contains it is published to PyPI.

# Maintainer guide

The rest of this file is how the maintainer works on accepted issues and releases.

## Local setup

```bash
just setup                 # install the project and the git hooks
just check                 # every quality gate; must pass before a commit
just audit                 # known vulnerabilities in the locked dependencies (needs network)
just check --integration   # also build the wheel and test it installed
```

## Branches and pull requests

```
42-short-title ──PR (squash)──▶  dev  ──PR (merge commit)──▶  main
                              │                             │
            every merge:      ▼          the merge:         ▼
            bump 0.2.0.devN, tag,        bump 0.2.0, tag, PyPI,
            GitHub pre-release,          GitHub release, merge
            open the release PR          main back into dev
```

1. **One branch per accepted issue**, from `dev`, named `<issue>-<short-title>` (GitHub's
   *Create a branch* on the issue does this). Add your changes under
   `## [Unreleased]` in `CHANGELOG.md`, and set `RELEASE` in `release_scope.env` to
   `patch`, `minor` or `major` if it is not set, or raise it if your change needs more.
   A scope never goes down before the release.
2. **Pull request into `dev`.** CI runs every gate, and only here: `just check` on
   Python 3.12 to 3.15 with `--integration` (including `check-release`: a scope, not
   lower than on `dev`, and entries under `[Unreleased]`; and the wheel, installed and run
   on each Python), and `just audit`. Write `Closes #<issue>` in the description. Merge
   with squash once `ci-ok` is green; the branch is deleted.
3. **Dev build** (`dev-build.yml`). The merge bumps `dev` to the next dev version, e.g.
   `0.1.0 → 0.2.0.dev0 → 0.2.0.dev1`, or onto a new line when the scope went up
   (`→ 1.0.0.dev0`). The bot commits and tags it on `dev`, publishes the wheel as a GitHub
   pre-release (try it: `uvx --from <wheel URL> mother --version`) and opens the release
   pull request `dev → main`, or updates the open one. The changelog and the scope stay
   as they are, so they keep collecting until the release.
4. **Release pull request `dev → main`.** It comes from `release/dev-to-main`, a copy of
   `dev` that every dev build moves forward, so merging it never deletes `dev` itself. It
   stays open and follows `dev`; every update runs all gates again. Merge it with a
   **merge commit** (never squash) when you want to release.
5. **Release** (`release.yml`). The merge bumps `main` to the stable version
   (`1.0.0.dev0 → 1.0.0`): `[Unreleased]` becomes `## [1.0.0] - <date>` under a fresh
   `[Unreleased]`, and `RELEASE` goes back to `placeholder`. The bot commits and tags it on
   `main`, publishes to PyPI and as a GitHub release, and merges `main` back into `dev`.
   If `dev` changed meanwhile and the back-merge conflicts, the job says how to merge it
   by hand.
