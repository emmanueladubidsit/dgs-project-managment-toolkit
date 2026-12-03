"""Plain data types shared by the extractors and the graph assembler. Nothing here holds source
bodies: only names, positions, parameter lists and one-line docs."""

from dataclasses import dataclass, field

SIGNATURE_LIMIT = 200
DOC_LIMIT = 200
MAX_DECORATORS = 5
MAX_CALLS_PER_SYMBOL = 120


@dataclass
class Sym:
    kind: str  # class | function | method
    name: str
    qname: str
    line_start: int
    line_end: int
    signature: str = ""
    decorators: list[str] = field(default_factory=list)
    route: str | None = None
    bases: list[str] = field(default_factory=list)
    doc: str | None = None
    parent: str | None = None  # qname of the enclosing class
    calls: set[str] = field(default_factory=set)  # simple names only, used to draw edges
    branches: int = 0  # decision points inside a function (cyclomatic complexity - 1)


@dataclass
class ImportRef:
    spec: str  # module path as written, without quotes
    names: list[str] = field(default_factory=list)  # imported member names, when listed
    level: int = 0  # leading dots of a Python relative import


@dataclass
class FileInfo:
    path: str
    language: str
    symbols: list[Sym] = field(default_factory=list)
    imports: list[ImportRef] = field(default_factory=list)
    calls: set[str] = field(default_factory=set)  # module-level calls
    parsed: bool = True
