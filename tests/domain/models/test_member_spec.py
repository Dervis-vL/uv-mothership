"""Tests for `mothership.domain.models.member_spec`."""

import pathlib

import pytest

from mothership.domain import constants, enums
from mothership.domain.models import member_spec, values, workspace

pytestmark = pytest.mark.unit

WEB = workspace.Member(values.ProjectName("web"), pathlib.PurePosixPath("apps/web"))
SPEC = member_spec.MemberSpec(
    path=values.MemberPath.parse("libs/data-utils"),
    description="Shared data helpers",
    deploy=enums.DeployKind.parse("wheel"),
)
NOSTROMO = workspace.Workspace(
    root=pathlib.Path("/nostromo"),
    python="3.13",
    members=(WEB,),
    release=workspace.ReleaseConfig(changelog="HISTORY.md", tag_format="{name}-{version}"),
)


def test_context_has_exactly_the_documented_variables() -> None:
    """The template context has one value per documented member variable, and no more."""
    # GIVEN a spec, a workspace with one member, an author and a repository

    # WHEN building the template context
    context = SPEC.template_context(
        workspace=NOSTROMO,
        author=values.Author("Ellen Ripley", "ripley@nostromo.test"),
        build_backend=values.BuildBackend("0.13.15"),
        repository=values.RepositoryUrl("https://github.com/weyland/nostromo"),
    )

    # THEN it has every documented variable, filled from the spec, workspace and tools
    assert set(context) == constants.MEMBER_VARIABLES
    assert context == {
        "name": "data-utils",
        "module": "data_utils",
        "group": "libs",
        "description": "Shared data helpers",
        "python": "3.13",
        "author_name": "Ellen Ripley",
        "author_email": "ripley@nostromo.test",
        "version": "0.0.0",
        "build_backend": "uv_build>=0.13.15,<0.14",
        "uv_version": "0.13.15",
        "changelog": "HISTORY.md",
        "scope_file": "release_scope.env",
        "scope_variable": "RELEASE",
        "tag_name": "data-utils-{new_version}",
        "deploy": ["wheel"],
        "classifiers": [
            "Programming Language :: Python :: 3",
            "Programming Language :: Python :: 3.13",
            "Typing :: Typed",
        ],
        "repository_url": "https://github.com/weyland/nostromo",
        "members": ["apps/web", "libs/data_utils"],
    }


def test_context_without_author_uv_or_repository() -> None:
    """Without a known author, uv version or repository, those variables are empty."""
    # GIVEN no author, uv version or repository

    # WHEN building the template context
    context = SPEC.template_context(
        workspace=NOSTROMO, author=None, build_backend=values.BuildBackend(), repository=None
    )

    # THEN they are empty and the build backend unpinned
    assert [context[key] for key in ("author_name", "author_email", "uv_version")] == [""] * 3
    assert (context["repository_url"], context["build_backend"]) == ("", "uv_build")


@pytest.mark.parametrize(
    ("deploy", "marker"),
    [
        ("wheel", "Typing :: Typed"),
        ("image, bundle", "Private :: Do Not Upload"),
        ("none", "Private :: Do Not Upload"),
    ],
)
def test_only_wheels_may_be_uploaded(deploy: str, marker: str) -> None:
    """A wheel is marked typed; anything else is private, which PyPI refuses to upload."""
    # GIVEN a member deployed as `deploy`
    spec = member_spec.MemberSpec(
        path=values.MemberPath.parse("apps/web"), deploy=enums.DeployKind.parse(deploy)
    )

    # WHEN listing its classifiers
    classifiers = spec.classifiers("3.14")

    # THEN they name the Python and carry the marker
    assert classifiers == sorted(
        [
            "Programming Language :: Python :: 3",
            "Programming Language :: Python :: 3.14",
            marker,
        ]
    )
