"""Strict GitHub URL validation (ADR 0013): only https://github.com/<owner>/<repo>."""

import re
from dataclasses import dataclass


class RepoAnalyzerError(ValueError):
    """A problem with the request or the repository, phrased safely for the user."""


@dataclass(frozen=True)
class RepoRef:
    owner: str
    repo: str

    @property
    def canonical_url(self) -> str:
        return f"https://github.com/{self.owner}/{self.repo}"

    @property
    def clone_url(self) -> str:
        return f"{self.canonical_url}.git"


_PATTERN = re.compile(
    r"https://github\.com/"
    r"(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/"
    r"(?P<repo>[A-Za-z0-9._-]{1,100}?)(?:\.git)?/?"
)
_MESSAGE = (
    "Enter a public GitHub repository link in the form https://github.com/owner/repository. "
    "Other hosts, branches, paths and addresses with credentials are not supported."
)


def parse_github_url(raw: str) -> RepoRef:
    """Return the owner and repository, or raise RepoAnalyzerError for anything else."""
    if not isinstance(raw, str) or len(raw) > 300:
        raise RepoAnalyzerError(_MESSAGE)
    m = _PATTERN.fullmatch(raw)
    if not m:
        raise RepoAnalyzerError(_MESSAGE)
    owner, repo = m.group("owner"), m.group("repo")
    if set(repo) <= {"."} or ".." in repo or owner.endswith("-"):
        raise RepoAnalyzerError(_MESSAGE)
    return RepoRef(owner=owner, repo=repo)
