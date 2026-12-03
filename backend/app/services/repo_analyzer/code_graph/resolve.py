"""Import resolution: an import becomes an edge to a repository file or folder where it can be
resolved by path rules, otherwise to an external package. Standard-library imports are left out
(they would dominate every graph) except database modules that matter to the data-layer quest.
Pure string work — nothing is executed or imported."""

import posixpath
import sys
from collections import defaultdict
from dataclasses import dataclass

from app.services.repo_analyzer.code_graph.model import ImportRef

JS_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
JS_BUILTINS = {
    "fs", "path", "os", "http", "https", "crypto", "stream", "util", "events", "url", "zlib",
    "child_process", "assert", "buffer", "net", "tls", "dns", "readline", "process", "module",
    "worker_threads", "cluster", "querystring", "string_decoder", "timers", "vm", "v8",
}  # fmt: skip
STDLIB_DATA = {"sqlite3", "database/sql", "java.sql"}
DATA_PREFIXES = (
    "sqlalchemy", "psycopg", "psycopg2", "asyncpg", "pymongo", "motor", "peewee", "tortoise",
    "sqlmodel", "django.db", "sqlite3", "pymysql", "aiosqlite", "databases", "redis",
    "@prisma/client", "prisma", "typeorm", "sequelize", "mongoose", "knex", "pg", "mysql",
    "mysql2", "better-sqlite3", "drizzle-orm", "@supabase", "mongodb", "ioredis",
    "database/sql", "gorm.io", "github.com/jmoiron/sqlx", "github.com/jackc/pgx",
    "go.mongodb.org", "github.com/lib/pq", "github.com/go-sql-driver", "java.sql",
    "javax.persistence", "jakarta.persistence", "org.hibernate", "org.springframework.data",
    "org.springframework.jdbc", "org.mybatis", "com.mongodb",
)  # fmt: skip


@dataclass(frozen=True)
class Target:
    kind: str  # file | folder | external
    name: str  # repository path, or package name for external
    data_layer: bool = False


def is_data_layer(spec: str) -> bool:
    return any(spec == p or spec.startswith((p + ".", p + "/")) for p in DATA_PREFIXES)


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a.split("/"), b.split("/"), strict=False):
        if x != y:
            break
        n += 1
    return n


class Resolver:
    def __init__(self, files: list[str]):
        self.files = set(files)
        self.py_index: dict[str, list[str]] = defaultdict(list)
        self.java_index: dict[str, list[str]] = defaultdict(list)
        self.go_dirs: set[str] = set()
        for rel in files:
            stem, ext = posixpath.splitext(rel)
            parts = stem.split("/")
            if ext == ".py":
                mod = parts[:-1] if parts[-1] == "__init__" else parts
                for k in range(min(len(mod), 4)):
                    self.py_index[".".join(mod[k:])].append(rel)
            elif ext == ".java":
                for k in range(len(parts)):
                    self.java_index["/".join(parts[k:])].append(rel)
            elif ext == ".go" and "/" in rel:
                self.go_dirs.add(posixpath.dirname(rel))

    # ------------------------------------------------------------------ dispatch
    def resolve(self, importer: str, language: str, ref: ImportRef) -> list[Target]:
        if language == "Python":
            return self._python(importer, ref)
        if language in {"JavaScript", "TypeScript"}:
            return self._js(importer, ref)
        if language == "Go":
            return self._go(ref)
        if language == "Java":
            return self._java(ref)
        return []

    def _pick(self, importer: str, candidates: list[str]) -> str | None:
        if not candidates:
            return None
        return max(candidates, key=lambda c: (_common_prefix(importer, c), -len(c)))

    # ------------------------------------------------------------------ Python
    def _py_module(self, importer: str, dotted: str) -> str | None:
        return self._pick(importer, self.py_index.get(dotted, []))

    def _python(self, importer: str, ref: ImportRef) -> list[Target]:
        if ref.level:
            base = posixpath.dirname(importer).split("/") if "/" in importer else []
            base = base[: max(0, len(base) - (ref.level - 1))]
            prefix = [p for p in base if p]
            tail = ref.spec.split(".") if ref.spec else []
            hits = []
            for name in ref.names:
                for cand in (
                    "/".join([*prefix, *tail, name]) + ".py",
                    "/".join([*prefix, *tail, name, "__init__.py"]),
                ):
                    if cand in self.files:
                        hits.append(cand)
                        break
            if not hits:
                for cand in (
                    "/".join([*prefix, *tail]) + ".py",
                    "/".join([*prefix, *tail, "__init__.py"]),
                ):
                    if cand in self.files:
                        hits.append(cand)
                        break
            return [Target("file", h) for h in dict.fromkeys(hits) if h != importer]
        parts = ref.spec.split(".")
        hits = [
            h for name in ref.names if (h := self._py_module(importer, ".".join([*parts, name])))
        ]
        if not hits and (h := self._py_module(importer, ref.spec)):
            hits = [h]
        if hits:
            return [Target("file", h) for h in dict.fromkeys(hits) if h != importer]
        top = parts[0]
        if top in sys.stdlib_module_names and not is_data_layer(ref.spec):
            return []
        return [Target("external", top, is_data_layer(ref.spec))]

    # ------------------------------------------------------------------ JavaScript / TypeScript
    def _js_file(self, base: str) -> str | None:
        stripped = base
        for ext in (".js", ".jsx", ".mjs", ".cjs"):
            if base.endswith(ext):
                stripped = base[: -len(ext)]  # ESM-style './x.js' that is really x.ts
        for cand in (
            base,
            *(stripped + e for e in JS_EXT),
            *(f"{base}/index{e}" for e in JS_EXT),
        ):
            if cand in self.files:
                return cand
        return None

    def _js(self, importer: str, ref: ImportRef) -> list[Target]:
        spec = ref.spec
        folder = posixpath.dirname(importer)
        found = None
        if spec.startswith("."):
            found = self._js_file(posixpath.normpath(posixpath.join(folder, spec)))
        elif spec.startswith(("@/", "~/")):
            top = importer.split("/")[0] if "/" in importer else ""
            for root in ("", "src/", f"{top}/" if top else "", f"{top}/src/" if top else ""):
                found = self._js_file(posixpath.normpath(root + spec[2:]))
                if found:
                    break
        elif spec.startswith("/"):
            return []
        else:
            if spec.startswith("node:") or spec in JS_BUILTINS:
                return []
            parts = spec.split("/")
            name = "/".join(parts[:2]) if spec.startswith("@") else parts[0]
            return [Target("external", name, is_data_layer(spec) or is_data_layer(name))]
        if found and found != importer:
            return [Target("file", found)]
        return []

    # ------------------------------------------------------------------ Go
    def _go(self, ref: ImportRef) -> list[Target]:
        spec = ref.spec
        best = max(
            (d for d in self.go_dirs if spec == d or spec.endswith("/" + d)),
            key=len,
            default=None,
        )
        if best:
            return [Target("folder", best)]
        parts = spec.split("/")
        if "." not in parts[0]:
            return [Target("external", spec, True)] if spec in STDLIB_DATA else []
        return [Target("external", "/".join(parts[:3]), is_data_layer(spec))]

    # ------------------------------------------------------------------ Java
    def _java(self, ref: ImportRef) -> list[Target]:
        parts = ref.spec.split(".")
        for end in (len(parts), len(parts) - 1):  # the second form covers static imports
            if end < 1:
                break
            hit = self._pick("", self.java_index.get("/".join(parts[:end]), []))
            if hit:
                return [Target("file", hit)]
        if parts[0] == "java" and ref.spec not in STDLIB_DATA and not is_data_layer(ref.spec):
            return []
        width = 2 if parts[0] in {"java", "javax", "jakarta"} else 3
        return [Target("external", ".".join(parts[:width]), is_data_layer(ref.spec))]
