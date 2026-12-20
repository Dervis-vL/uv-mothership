# uv-mothership: every check, build and release step, locally and in CI.
#
# CI calls these recipes, so moving to another CI system means rewriting the triggers,
# not the logic. The flow (see CONTRIBUTING.md):
#   PR into dev   -> check (with --integration), audit
#   merge to dev  -> bump dev, push-release dev, build, publish-dev
#   merge to main -> bump release, push-release main, build, publish-pypi, publish-github
# Opening the release pull request and merging main back into dev are GitHub-only steps,
# so they live in the workflows.

# --- settings -------------------------------------------------------------------

set shell              := ["bash", "-euo", "pipefail", "-c"]
set script-interpreter := ["bash", "-euo", "pipefail"]
set positional-arguments
set default-list

# --- vars -----------------------------------------------------------------------

_uv := require("uv")
run := quote(_uv) + " run"

# Release information: the scope of the next release and its changelog.
_scope_file := "release_scope.env"
_scope_var  := "RELEASE"
_changelog  := "CHANGELOG.md"

# Release tags are v<version>; dev versions look like 0.2.0.dev3.
_tag_prefix := "v"

# Branches: features merge into dev, dev merges into main to release.
_dev_branch  := "dev"
_main_branch := "main"

# Where publish-pypi checks for files that are already uploaded.
_pypi_simple := "https://pypi.org/simple/"

# Colours for the log lines.
green  := style("bold") + style("green")
yellow := style("yellow")
blue   := style("blue")
red    := style("bold") + style("red")
nc     := NORMAL

# --- setup ----------------------------------------------------------------------

[doc("Install the project and the git hooks.")]
[group("Setup")]
setup:
    @echo -e "{{ blue }}🛸 Installing the project and the git hooks...{{ nc }}"
    uv sync
    {{ run }} prek install
    @echo -e "{{ green }}✓ Mothership is go.{{ nc }}"

# --- quality checks -------------------------------------------------------------

[doc("Check that uv.lock is up to date.")]
[group("Quality Checks")]
check-lock:
    @echo -e "{{ blue }}🔍 Checking the lock file...{{ nc }}"
    uv lock --check
    @echo -e "{{ green }}✓ uv.lock is up to date.{{ nc }}"

[doc("Lint and format with ruff, applying its fixes; fails if it changed files or errors remain.")]
[group("Quality Checks")]
[script]
fix:
    echo -e "{{ blue }}🔧 Linting and formatting...{{ nc }}"
    # Both always run, so one call applies every fix; either one failing fails the gate.
    status=0
    {{ run }} ruff check . --fix --exit-non-zero-on-fix || status=1
    {{ run }} ruff format . --exit-non-zero-on-format || status=1
    if (( status )); then
        echo -e "{{ red }}✗ Ruff changed files or found errors it cannot fix (see above): review, fix and commit.{{ nc }}" >&2
        exit 1
    fi
    echo -e "{{ green }}✓ Lint and formatting are clean.{{ nc }}"

[doc("Type check.")]
[group("Quality Checks")]
check-type:
    @echo -e "{{ blue }}🔍 Type checking...{{ nc }}"
    {{ run }} ty check
    @echo -e "{{ green }}✓ Types passed.{{ nc }}"

[doc("Check for missing, unused and misplaced dependencies.")]
[group("Quality Checks")]
check-deps:
    @echo -e "{{ blue }}🔍 Checking dependencies...{{ nc }}"
    {{ run }} deptry src
    @echo -e "{{ green }}✓ Dependencies are honest.{{ nc }}"

[doc("Check the release information: a scope, not lower than on <base>, and changelog entries.")]
[group("Quality Checks")]
[script]
check-release base=env("GITHUB_BASE_REF", _dev_branch):
    echo -e "{{ blue }}🔍 Checking the release information...{{ nc }}"
    rank() { case "$1" in patch) echo 1 ;; minor) echo 2 ;; major) echo 3 ;; *) echo 0 ;; esac; }

    scope="$({{ just_executable() }} scope)"
    if [[ -z "$scope" ]]; then
        echo -e "{{ red }}✗ Set {{ _scope_var }}=patch, minor or major in {{ _scope_file }}.{{ nc }}" >&2
        exit 1
    fi
    echo "  {{ _scope_var }}=$scope"

    if base_file="$(git show "origin/$1:{{ _scope_file }}" 2>/dev/null)"; then
        base_scope="$(sed -nE 's/^{{ _scope_var }}=(patch|minor|major)$/\1/p' <<<"$base_file")"
        if (( $(rank "$scope") < $(rank "$base_scope") )); then
            echo -e "{{ red }}✗ {{ _scope_var }}=$scope is lower than $base_scope on $1: a scope may only go up until the release.{{ nc }}" >&2
            exit 1
        fi
        echo "  not lower than on $1 (${base_scope:-not set})"
    else
        echo -e "{{ yellow }}! No {{ _scope_file }} on origin/$1: skipping the check that the scope did not go down.{{ nc }}"
    fi

    if ! sed -n '/^## \[Unreleased\]/,/^## \[[0-9]/p' {{ _changelog }} | grep -q '^- '; then
        echo -e "{{ red }}✗ Add your changes under ## [Unreleased] in {{ _changelog }}.{{ nc }}" >&2
        exit 1
    fi
    echo "  {{ _changelog }} has entries under [Unreleased]"

    # Into main: release only what the dev build finished, i.e. the tag of this version
    # must be on dev's latest commit. Until the dev build pushes it, this stays red, and
    # its push re-runs the checks.
    if [[ "$1" == "{{ _main_branch }}" ]]; then
        tag="{{ _tag_prefix }}$(uv version --short)"
        tagged="$(git rev-parse --quiet --verify "$tag^{commit}" || true)"
        if [[ "$tagged" != "$(git rev-parse "origin/{{ _dev_branch }}")" ]]; then
            echo -e "{{ red }}✗ The dev build of {{ _dev_branch }}'s latest commit is not done yet: this release waits for it.{{ nc }}" >&2
            exit 1
        fi
        echo "  the dev build of {{ _dev_branch }}'s latest commit is done ($tag)"
    fi
    echo -e "{{ green }}✓ Release information is complete.{{ nc }}"

[doc("Run the tests with coverage; extra args go to pytest, e.g. --integration.")]
[group("Quality Checks")]
test *args:
    @echo -e "{{ blue }}🧪 Running the tests...{{ nc }}"
    {{ run }} pytest --cov --cov-report=term-missing "$@"
    @echo -e "{{ green }}✓ Tests passed.{{ nc }}"

[doc("Run every quality gate; extra args go to pytest, e.g. --integration.")]
[group("Quality Checks")]
check *args: check-lock fix check-type check-deps check-release
    @{{ just_executable() }} test "$@"
    @echo -e "{{ green }}👍 Quality gate passed. Mothership is go.{{ nc }}"

[doc("Audit every locked dependency for known vulnerabilities (needs network).")]
[group("Quality Checks")]
audit:
    @echo -e "{{ blue }}🔒 Auditing the locked dependencies...{{ nc }}"
    uv audit --locked --preview-features audit-command
    @echo -e "{{ green }}✓ No known vulnerabilities.{{ nc }}"

# --- build ----------------------------------------------------------------------

[doc("Build the sdist and wheel into dist/, as they would be published.")]
[group("Build")]
build:
    @echo -e "{{ blue }}📦 Building $(uv version --short)...{{ nc }}"
    rm -rf dist
    uv build --no-sources
    @echo -e "{{ green }}✓ Built:{{ nc }} $(ls dist | tr '\n' ' ')"

# --- release --------------------------------------------------------------------
# The scope of the next release lives in the scope file (e.g. RELEASE=minor). Every merge
# into dev bumps to the next dev version; the merge into main bumps to the stable one,
# which also releases the changelog and resets the scope to placeholder.

[doc("Print the release scope: patch, minor or major; empty if not chosen yet.")]
[group("Release")]
scope:
    @printf '%s\n' "$(sed -nE 's/^{{ _scope_var }}=(patch|minor|major)$/\1/p' {{ _scope_file }})"

[doc("Bump the version, then commit and tag it: `dev` after a merge into dev, `release` after the merge into main. --dry-run only shows the new version.")]
[group("Release")]
[arg("dry_run", long="dry-run", value="true")]
[script]
bump kind="release" dry_run="false":
    # Bump part $1, or with --dry-run stop after showing what it would become.
    apply() {
        if [[ "$dry_run" == "true" ]]; then
            echo -e "{{ yellow }}! Dry run: nothing changed, committed or tagged.{{ nc }}"
            exit 0
        fi
        {{ run }} bump-my-version bump "$1"
    }

    # True if version $1 is higher than version $2 (both X.Y.Z).
    higher() { [[ "$1" != "$2" && "$(printf '%s\n' "$1" "$2" | sort -V | tail -n 1)" == "$1" ]]; }

    # The next dev version. From a stable version, start the line the scope asks for
    # (0.1.0 → 0.2.0.dev0). On a dev version, stay on its line (→ 0.2.0.dev1) unless the
    # scope now asks for a higher one (major: → 1.0.0.dev0).
    bump_dev() {
        scope="$({{ just_executable() }} scope)"
        if [[ -z "$scope" ]]; then
            echo -e "{{ red }}✗ No release scope in {{ _scope_file }}; check-release should have caught this.{{ nc }}" >&2
            exit 1
        fi
        part="$scope"
        if [[ "$current" == *.dev* ]]; then
            last="$(git describe --tags --abbrev=0 --match '{{ _tag_prefix }}[0-9]*' --exclude '*.dev*' 2>/dev/null || true)"
            if [[ -z "$last" ]]; then
                echo -e "{{ yellow }}! No stable release tag ({{ _tag_prefix }}X.Y.Z) yet: counting from 0.0.0.{{ nc }}"
                last="{{ _tag_prefix }}0.0.0"
            fi
            line="$({{ run }} bump-my-version show --current-version "${last#{{ _tag_prefix }}}" --increment "$scope" new_version)"
            if ! higher "${line%.dev*}" "${current%.dev*}"; then
                part="dev"
            fi
        fi
        new="$({{ run }} bump-my-version show --increment "$part" new_version)"
        echo "  $current → $new ({{ _scope_var }}=$scope, bump $part)"
        apply "$part"
        echo -e "{{ green }}✓ Committed and tagged {{ _tag_prefix }}$new.{{ nc }}"
    }

    # The stable version (0.2.0.dev3 → 0.2.0): releases the changelog, resets the scope.
    bump_release() {
        if [[ "$current" != *.dev* ]]; then
            if git rev-parse --quiet --verify "refs/tags/{{ _tag_prefix }}$current" >/dev/null; then
                echo -e "{{ yellow }}! $current is already bumped and tagged; nothing to do.{{ nc }}"
                exit 0
            fi
            echo -e "{{ red }}✗ $current is not a dev version: merge dev into main to release.{{ nc }}" >&2
            exit 1
        fi
        new="$({{ run }} bump-my-version show --increment stage new_version)"
        echo "  $current → $new"
        apply stage
        echo -e "{{ green }}✓ Committed and tagged {{ _tag_prefix }}$new; {{ _changelog }} released, scope reset.{{ nc }}"
    }

    dry_run="$2"
    current="$({{ run }} bump-my-version show current_version)"
    case "$1" in
        dev)     echo -e "{{ blue }}🔖 Bumping the dev version...{{ nc }}";       bump_dev ;;
        release) echo -e "{{ blue }}🔖 Bumping to the stable version...{{ nc }}"; bump_release ;;
        *)       echo -e "{{ red }}✗ Bump dev or release, not '$1'.{{ nc }}" >&2; exit 1 ;;
    esac

[doc("Push this commit to <branch>, with the tag of its version, in one go.")]
[group("Release")]
[script]
push-release branch:
    version="$(uv version --short)"
    echo -e "{{ blue }}⬆ Pushing {{ _tag_prefix }}$version to $1...{{ nc }}"
    if ! git push --atomic origin "HEAD:refs/heads/$1" "refs/tags/{{ _tag_prefix }}$version"; then
        echo -e "{{ red }}✗ $1 moved on while this build ran, so nothing was pushed.{{ nc }}" >&2
        echo "  The build that the newer commit started takes over and includes this one." >&2
        exit 1
    fi
    echo -e "{{ green }}✓ Pushed {{ _tag_prefix }}$version to $1.{{ nc }}"

[doc("Publish dist/ as a GitHub pre-release of its tag (CI, after a merge into dev).")]
[group("Release")]
[script]
publish-dev:
    version="$(uv version --short)"
    echo -e "{{ blue }}🚀 Publishing {{ _tag_prefix }}$version as a GitHub pre-release...{{ nc }}"
    gh release create "{{ _tag_prefix }}$version" dist/* --verify-tag --prerelease \
        --title "{{ _tag_prefix }}$version" \
        --notes "Development build of $(git rev-parse --short HEAD) on {{ _dev_branch }}. Try it with: uvx --from <wheel URL> mother --version"
    echo -e "{{ green }}✓ Published {{ _tag_prefix }}$version.{{ nc }}"

[doc("Publish dist/ to PyPI: trusted publishing in CI, or UV_PUBLISH_TOKEN locally.")]
[group("Release")]
publish-pypi:
    @echo -e "{{ blue }}🚀 Publishing $(uv version --short) to PyPI...{{ nc }}"
    uv publish --check-url {{ _pypi_simple }}
    @echo -e "{{ green }}✓ Published to PyPI.{{ nc }}"

[doc("Publish dist/ as the GitHub release of its tag (CI, after publish-pypi).")]
[group("Release")]
[script]
publish-github:
    version="$(uv version --short)"
    echo -e "{{ blue }}🚀 Publishing the GitHub release {{ _tag_prefix }}$version...{{ nc }}"
    if gh release view "{{ _tag_prefix }}$version" >/dev/null 2>&1; then
        echo -e "{{ yellow }}! {{ _tag_prefix }}$version is already released on GitHub; nothing to do.{{ nc }}"
        exit 0
    fi
    gh release create "{{ _tag_prefix }}$version" dist/* --verify-tag --latest \
        --title "{{ _tag_prefix }}$version" --generate-notes
    echo -e "{{ green }}✓ Published {{ _tag_prefix }}$version.{{ nc }}"
