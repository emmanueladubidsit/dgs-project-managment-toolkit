"""File extension -> tree-sitter grammar, with graceful degradation: a grammar that cannot be
loaded makes that language file-level (folders and files only); nothing else is affected.
Only the individually vetted grammar wheels listed in pyproject.toml are used."""

import importlib
from dataclasses import dataclass
from functools import cache

from tree_sitter import Language

# Languages shown as file nodes even when they are not parsed (programming languages only).
FILE_LEVEL_EXT = {
    ".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".kts",
    ".cs", ".rb", ".php", ".swift", ".c", ".h", ".cpp", ".cc", ".hpp", ".scala", ".dart",
    ".sh", ".vue", ".svelte", ".lua", ".ex", ".exs", ".r", ".sql",
}  # fmt: skip


@dataclass(frozen=True)
class GrammarSpec:
    name: str  # extractor key and display name
    module: str
    function: str


GRAMMARS = {
    ".py": GrammarSpec("python", "tree_sitter_python", "language"),
    ".js": GrammarSpec("javascript", "tree_sitter_javascript", "language"),
    ".jsx": GrammarSpec("javascript", "tree_sitter_javascript", "language"),
    ".mjs": GrammarSpec("javascript", "tree_sitter_javascript", "language"),
    ".cjs": GrammarSpec("javascript", "tree_sitter_javascript", "language"),
    ".ts": GrammarSpec("typescript", "tree_sitter_typescript", "language_typescript"),
    ".tsx": GrammarSpec("typescript", "tree_sitter_typescript", "language_tsx"),
    ".go": GrammarSpec("go", "tree_sitter_go", "language"),
    ".java": GrammarSpec("java", "tree_sitter_java", "language"),
}


@cache
def _load(module: str, function: str) -> Language | None:
    try:
        return Language(getattr(importlib.import_module(module), function)())
    except Exception:  # noqa: BLE001 — a missing or incompatible grammar must only degrade
        return None


def grammar_for(extension: str) -> tuple[str, Language] | None:
    """(extractor name, grammar) for an extension, or None when it is file-level only."""
    spec = GRAMMARS.get(extension.lower())
    if spec is None:
        return None
    language = _load(spec.module, spec.function)
    return (spec.name, language) if language is not None else None


def is_code_file(extension: str) -> bool:
    return extension.lower() in FILE_LEVEL_EXT
