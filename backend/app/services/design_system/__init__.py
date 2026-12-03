"""Design-system theme parser (ADR 0017, slice 2a): Markdown in, theme and report out."""

from app.services.design_system.parser import parse
from app.services.design_system.report import build_report
from app.services.design_system.theme import build_theme, frozen_copy

MAX_MARKDOWN_BYTES = 200 * 1024

__all__ = ["MAX_MARKDOWN_BYTES", "analyse", "frozen_copy"]


def analyse(markdown: str) -> tuple[dict, dict]:
    """Parse untrusted Markdown into ``(theme, report)``. Pure; nothing is stored or executed."""
    found, warnings, stats = parse(markdown)
    theme = build_theme(found)
    return theme, build_report(theme, warnings, stats)
