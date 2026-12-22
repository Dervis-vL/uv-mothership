"""What the user chose for a new member."""

import dataclasses
from typing import ClassVar

from mothership.domain import enums
from mothership.domain.models import values
from mothership.domain.models import workspace as ws


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class MemberSpec:
    """Everything the user decides about a new member; the rest is derived.

    Attributes:
        path: Its group and name.
        description: Its one-line description; may be empty.
        deploy: How it is deployed; none by default.
        dependents: Existing members that will depend on it.
    """

    path: values.MemberPath
    description: str = ""
    deploy: enums.DeployKind = enums.DeployKind.NONE
    dependents: tuple[ws.Member, ...] = ()

    START_VERSION: ClassVar[str] = "0.0.0"
    """A new member's version: its first release, with `RELEASE=minor`, is `0.1.0`."""

    PRIVATE: ClassVar[str] = "Private :: Do Not Upload"
    """The classifier PyPI refuses: it keeps members that are not wheels off the index."""

    @property
    def name(self) -> values.ProjectName:
        """The member's distribution name."""
        return self.path.name

    def classifiers(self, python: str) -> list[str]:
        """Return the member's trove classifiers.

        Every member names its Python. A wheel is typed (it ships `py.typed`); any other
        member is marked private, so it can never be uploaded to PyPI by accident.

        Args:
            python: The workspace Python, e.g. `3.14`.

        Returns:
            The classifiers, sorted.
        """
        found = [
            "Programming Language :: Python :: 3",
            f"Programming Language :: Python :: {python}",
        ]
        found.append("Typing :: Typed" if enums.DeployKind.WHEEL in self.deploy else self.PRIVATE)
        return sorted(found)

    def template_context(
        self,
        *,
        workspace: ws.Workspace,
        author: values.Author | None,
        build_backend: values.BuildBackend,
        repository: values.RepositoryUrl | None,
    ) -> dict[str, object]:
        """Plain values for the member templates: the variables of `MEMBER_VARIABLES`.

        Args:
            workspace: The workspace the member joins, for its Python, members and
                release config.
            author: Who writes the member, if known.
            build_backend: The build backend requirement.
            repository: The repository's web address, if known.

        Returns:
            One plain value per template variable.
        """
        release = workspace.release
        members = {member.path for member in workspace.members} | {self.path.directory}
        return {
            "name": self.name.value,
            "module": self.path.module,
            "group": self.path.group,
            "description": self.description,
            "python": workspace.python,
            "author_name": "" if author is None else author.name,
            "author_email": "" if author is None else author.email,
            "version": self.START_VERSION,
            "build_backend": str(build_backend),
            "uv_version": build_backend.uv_version or "",
            "changelog": release.changelog,
            "scope_file": release.scope_file,
            "scope_variable": release.scope_variable,
            "tag_name": release.tag_name(self.name),
            "deploy": self.deploy.labels,
            "classifiers": self.classifiers(workspace.python),
            "repository_url": "" if repository is None else repository.value,
            "members": [str(path) for path in sorted(members)],
        }
