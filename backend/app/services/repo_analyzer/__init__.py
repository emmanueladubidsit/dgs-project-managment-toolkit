"""GitHub repository analyzer (ADR 0013). See each module for its single responsibility:
url (validation), fetch (hardened shallow clone), manifests, facts (rule-based analysis),
hints (rule-based integration hints), draft (AI narrative), runner (lifecycle). ADR 0015 adds
local (a local folder read in place), ai_gate (opt-in AI), review/ (rule-based findings) and
review_docs (Word/PowerPoint/Markdown/PDF review documents)."""

from app.services.repo_analyzer.facts import analyse
from app.services.repo_analyzer.fetch import build_clone_command, git_clone, temp_checkout
from app.services.repo_analyzer.hints import integration_hints
from app.services.repo_analyzer.runner import (
    create_analysis,
    create_local_analysis,
    fail_stale,
    paste_answer,
    run_analysis,
    start_in_background,
)
from app.services.repo_analyzer.url import RepoAnalyzerError, RepoRef, parse_github_url

__all__ = [
    "RepoAnalyzerError",
    "RepoRef",
    "analyse",
    "build_clone_command",
    "create_analysis",
    "create_local_analysis",
    "fail_stale",
    "git_clone",
    "integration_hints",
    "paste_answer",
    "parse_github_url",
    "run_analysis",
    "start_in_background",
    "temp_checkout",
]
