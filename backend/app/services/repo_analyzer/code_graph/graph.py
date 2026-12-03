"""Assemble the code graph of an already-prepared folder: walk (symlink-safe, secret-free),
parse, extract, resolve imports/calls, apply bounds and compute degrees and explanations.

`build_graph` works on any folder path, so a later increment (ADR 0015, local repositories) can
reuse it unchanged. Stored data: names, kinds, positions, parameter lists, one-line docs and
neighbour names — never bodies, whole files, extra comments or author names."""

import posixpath
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.code_graph import (
    describe,
    extract_go,
    extract_java,
    extract_js_ts,
    extract_python,
)
from app.services.repo_analyzer.code_graph.languages import grammar_for, is_code_file
from app.services.repo_analyzer.code_graph.model import DOC_LIMIT, SIGNATURE_LIMIT, FileInfo
from app.services.repo_analyzer.code_graph.parse import parse_source, read_source
from app.services.repo_analyzer.code_graph.resolve import Resolver

Cleaner = Callable[[str | None, int | None], str | None]
GENERIC_NAMES = {
    "get", "set", "add", "run", "main", "init", "close", "open", "read", "write", "update",
    "delete", "remove", "append", "items", "keys", "values", "join", "split", "format", "print",
    "len", "str", "int", "list", "dict", "test", "new", "call", "apply", "start", "stop", "find",
}  # fmt: skip
MAX_CALL_EDGES_PER_SYMBOL = 30
KIND_ORDER = {"folder": 0, "file": 1, "external": 2, "class": 3, "function": 4, "method": 5}


@dataclass(frozen=True)
class Limits:
    max_files: int = 3000
    max_symbols: int = 5000
    max_edges: int = 15000
    max_seconds: float = 120.0


@dataclass
class GraphResult:
    nodes: list[dict]
    edges: list[dict]
    stats: dict
    truncated: dict


def _extract(name: str, tree, rel: str) -> FileInfo:
    root = tree.root_node
    if name == "python":
        return extract_python.extract(root, rel)
    if name in {"javascript", "typescript"}:
        return extract_js_ts.extract(
            root, rel, "TypeScript" if name == "typescript" else "JavaScript"
        )
    if name == "go":
        return extract_go.extract(root, rel)
    return extract_java.extract(root, rel)


def _is_test(rel: str) -> bool:
    parts = rel.split("/")
    return bool(facts_mod.TEST_FILE.search(parts[-1])) or any(
        p.lower() in facts_mod.TEST_DIR_NAMES for p in parts[:-1]
    )


def _test_stem(name: str) -> str:
    stem = name.rsplit(".", 1)[0]
    for suffix in (".test", ".spec"):
        stem = stem.removesuffix(suffix)
    low = stem.lower()
    low = low.removeprefix("test_").removesuffix("_test")
    for suffix in ("tests", "test"):
        if low.endswith(suffix) and len(low) > len(suffix):
            low = low[: -len(suffix)]
            break
    return low.strip("_-.")


class _Builder:
    def __init__(self, root: Path, clean: Cleaner, limits: Limits):
        self.root, self.clean, self.limits = root, clean, limits
        self.nodes: dict[str, dict] = {}
        self.edges: dict[tuple[str, str, str], dict] = {}
        self.infos: dict[str, FileInfo] = {}
        self.sym_ids: dict[tuple[str, str], str] = {}
        self.by_name: dict[str, list[dict]] = defaultdict(list)
        self.import_targets: dict[str, set[str]] = defaultdict(set)
        self.stats: dict = {
            "files_parsed": 0, "files_file_level": 0, "files_too_large_or_unreadable": 0,
            "parse_failures": 0, "languages": {}, "grammars_unavailable": [],
        }  # fmt: skip
        self.truncated = {"files": False, "symbols": False, "edges": False, "time": False}
        self.started = time.monotonic()

    # ------------------------------------------------------------------ nodes
    def _add_folders(self, rel: str) -> str | None:
        parent = None
        parts = rel.split("/")[:-1]
        for i in range(len(parts)):
            path = "/".join(parts[: i + 1])
            fid = f"d:{path}"
            if fid not in self.nodes:
                self.nodes[fid] = {
                    "id": fid, "kind": "folder", "name": parts[i], "qname": path, "path": path,
                    "parent": parent,
                }  # fmt: skip
            parent = fid
        return parent

    def _file(self, rel: str, info: FileInfo) -> None:
        self.infos[rel] = info
        fid = f"f:{rel}"
        self.nodes[fid] = {
            "id": fid, "kind": "file", "name": posixpath.basename(rel), "qname": rel, "path": rel,
            "parent": self._add_folders(rel), "language": info.language,
            "parsed": info.parsed, "is_test": _is_test(rel),
        }  # fmt: skip
        for sym in info.symbols:
            if not sym.name:
                continue
            sid = f"s:{rel}::{sym.qname}"
            if sid in self.nodes:
                sid += f"#{sym.line_start}"
            self.sym_ids[(rel, sym.qname)] = self.sym_ids.get((rel, sym.qname), sid)
            decorators = [self.clean(d, 120) or "" for d in sym.decorators]
            node = {
                "id": sid, "kind": sym.kind, "name": sym.name, "qname": sym.qname, "path": rel,
                "parent": None, "_parent_qname": sym.parent, "language": info.language,
                "line_start": sym.line_start, "line_end": sym.line_end,
                "signature": self.clean(sym.signature, SIGNATURE_LIMIT) or "",
                "decorators": decorators, "route": self.clean(sym.route, 160),
                "bases": [self.clean(b, 120) or "" for b in sym.bases][:8],
                "doc": self.clean(sym.doc, DOC_LIMIT), "branches": sym.branches,
            }  # fmt: skip
            self.nodes[sid] = node
            self.by_name[sym.name].append(node)

    # ------------------------------------------------------------------ edges
    def _edge(self, source: str, target: str, kind: str, approximate: bool = False) -> None:
        if source == target:
            return
        self.edges.setdefault(
            (source, target, kind), {"source": source, "target": target, "kind": kind,
                                     "approximate": approximate},
        )  # fmt: skip

    def _external(self, name: str, data_layer: bool) -> str:
        xid = f"x:{name}"
        node = self.nodes.setdefault(
            xid,
            {"id": xid, "kind": "external", "name": name, "qname": name, "path": None,
             "parent": None, "external": True, "data_layer": False},
        )  # fmt: skip
        node["data_layer"] = node["data_layer"] or data_layer
        return xid

    def resolve_imports(self) -> None:
        resolver = Resolver(sorted(self.infos))
        for rel, info in self.infos.items():
            for ref in info.imports:
                for t in resolver.resolve(rel, info.language, ref):
                    if t.kind == "external":
                        self._edge(f"f:{rel}", self._external(t.name, t.data_layer), "imports")
                        continue
                    target = f"{'f' if t.kind == 'file' else 'd'}:{t.name}"
                    if target in self.nodes:
                        self._edge(f"f:{rel}", target, "imports")
                        if t.kind == "file":
                            self.import_targets[rel].add(t.name)
                        else:
                            self.import_targets[rel].update(
                                p for p in self.infos if posixpath.dirname(p) == t.name
                            )

    def _find(self, rel: str, name: str, kinds: set[str], exclude: str | None = None):
        """Best-effort name resolution: same file, then imported files, then a unique global."""
        cands = [n for n in self.by_name.get(name, []) if n["kind"] in kinds and n["id"] != exclude]
        if not cands:
            return None, False
        same = [n for n in cands if n["path"] == rel]
        if same:
            return same[0], False
        imported = [n for n in cands if n["path"] in self.import_targets.get(rel, ())]
        if len(imported) == 1:
            return imported[0], False
        if len(cands) == 1 and name not in GENERIC_NAMES and len(name) > 3:
            return cands[0], True
        return None, False

    def resolve_calls_and_bases(self) -> None:
        for rel, info in self.infos.items():
            for name in sorted(info.calls)[:MAX_CALL_EDGES_PER_SYMBOL]:
                target, _ = self._find(rel, name, {"function", "class", "method"})
                if target:
                    self._edge(f"f:{rel}", target["id"], "calls", True)
            for sym in info.symbols:
                sid = self.sym_ids.get((rel, sym.qname))
                if not sid:
                    continue
                for name in sorted(sym.calls)[:MAX_CALL_EDGES_PER_SYMBOL]:
                    target, _ = self._find(rel, name, {"function", "class", "method"}, exclude=sid)
                    if target:
                        self._edge(sid, target["id"], "calls", True)
                for base in sym.bases:
                    target, approx = self._find(rel, base.split(".")[-1], {"class"}, exclude=sid)
                    if target:
                        self._edge(sid, target["id"], "inherits", approx)

    def link_tests(self) -> None:
        sources: dict[str, list[str]] = defaultdict(list)
        for rel, node in ((r, self.nodes[f"f:{r}"]) for r in self.infos):
            if not node["is_test"]:
                stem = posixpath.basename(rel).rsplit(".", 1)[0].lower()
                sources[stem].append(rel)
        for rel in sorted(self.infos):
            if not self.nodes[f"f:{rel}"]["is_test"]:
                continue
            cands = sources.get(_test_stem(posixpath.basename(rel)), [])
            if not cands:
                continue
            imported = [c for c in cands if c in self.import_targets.get(rel, ())]
            pool = imported or cands

            def closeness(c: str, rel: str = rel) -> tuple[int, int]:
                same = sum(1 for a, b in zip(rel.split("/"), c.split("/"), strict=False) if a == b)
                return (same, -len(c))

            self._edge(f"f:{rel}", f"f:{max(pool, key=closeness)}", "tests_for")

    # ------------------------------------------------------------------ bounds and finishing
    def _degrees(self) -> Counter:
        deg: Counter = Counter()
        for e in self.edges.values():
            deg[e["source"]] += 1
            deg[e["target"]] += 1
        return deg

    def apply_bounds(self) -> None:
        deg = self._degrees()
        symbols = [n for n in self.nodes.values() if n["kind"] in {"class", "function", "method"}]
        if len(symbols) > self.limits.max_symbols:
            self.truncated["symbols"] = True
            symbols.sort(key=lambda n: (-deg[n["id"]], KIND_ORDER[n["kind"]], n["path"], n["id"]))
            for n in symbols[self.limits.max_symbols :]:
                del self.nodes[n["id"]]
            self.edges = {
                k: e
                for k, e in self.edges.items()
                if e["source"] in self.nodes and e["target"] in self.nodes
            }
        if len(self.edges) > self.limits.max_edges:
            self.truncated["edges"] = True
            ranked = sorted(
                self.edges.items(),
                key=lambda kv: (-(deg[kv[1]["source"]] + deg[kv[1]["target"]]), kv[0]),
            )
            self.edges = dict(ranked[: self.limits.max_edges])
        used = {e["source"] for e in self.edges.values()} | {
            e["target"] for e in self.edges.values()
        }
        for nid in [
            n["id"] for n in self.nodes.values() if n["kind"] == "external" and n["id"] not in used
        ]:
            del self.nodes[nid]  # fmt: skip

    def finish(self) -> list[dict]:
        for node in self.nodes.values():
            qname = node.pop("_parent_qname", None)
            if node["kind"] in {"class", "function", "method"}:
                parent = self.sym_ids.get((node["path"], qname)) if qname else None
                node["parent"] = parent if parent in self.nodes else f"f:{node['path']}"
        deg = self._degrees()
        out_names: dict[str, list[tuple[int, str]]] = defaultdict(list)
        in_names: dict[str, list[tuple[int, str]]] = defaultdict(list)
        for e in self.edges.values():
            s, t = self.nodes[e["source"]], self.nodes[e["target"]]
            out_names[s["id"]].append((deg[t["id"]], t["qname"]))
            in_names[t["id"]].append((deg[s["id"]], s["qname"]))
        defines: dict[str, Counter] = defaultdict(Counter)
        for n in self.nodes.values():
            if n["kind"] in {"class", "function", "method"}:
                defines[f"f:{n['path']}"][n["kind"]] += 1
            if n["kind"] in {"file", "folder"} and n.get("parent"):
                defines[n["parent"]]["file" if n["kind"] == "file" else "folder"] += 1
        files_by_id = {n["id"]: n for n in self.nodes.values() if n["kind"] == "file"}
        for n in self.nodes.values():
            n["degree"] = deg[n["id"]]
            for key, bucket in (("uses", out_names), ("used_by", in_names)):
                names = sorted(bucket[n["id"]], key=lambda x: (-x[0], x[1]))
                unique = list(dict.fromkeys(name for _d, name in names))
                n[key], n[f"{key}_count"] = unique[: describe.NEIGHBOUR_LIMIT], len(unique)
            if n["kind"] in {"file", "class", "function", "method"}:
                f = files_by_id.get(f"f:{n['path']}")
                n["role"] = describe.role_for(n["path"], bool(f and f.get("is_test")))
            elif n["kind"] == "folder":
                n["role"] = describe.role_for(n["path"] + "/")
            n["explanation"] = describe.explain(n, dict(defines[n["id"]]))
        return sorted(self.nodes.values(), key=lambda n: (KIND_ORDER[n["kind"]], n["id"]))


def build_graph(
    root: Path, clean: Cleaner, *, max_files: int, max_bytes: int, limits: Limits = Limits()
) -> GraphResult:
    """Build the graph for an already-prepared folder (never follows links, never reads secrets)."""
    walked = facts_mod.walk(root, max_files, max_bytes)
    code = sorted(
        ((rel, size) for rel, size in walked["files"] if is_code_file(Path(rel).suffix)),
        key=lambda fs: (fs[0].count("/"), fs[0]),
    )
    b = _Builder(root, clean, limits)
    if len(code) > limits.max_files:
        b.truncated["files"] = True
    languages: Counter = Counter()
    missing: set[str] = set()
    for rel, _size in code[: limits.max_files]:
        ext = Path(rel).suffix.lower()
        lang_name = facts_mod.LANGUAGES.get(ext, ext)
        info = FileInfo(path=rel, language=lang_name, parsed=False)
        grammar = grammar_for(ext)
        if grammar is None:
            if ext in {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".java"}:
                missing.add(lang_name)
        elif time.monotonic() - b.started > limits.max_seconds:
            b.truncated["time"] = True
        else:
            data = read_source(root / rel)
            tree = parse_source(grammar[1], data) if data is not None else None
            if data is None:
                b.stats["files_too_large_or_unreadable"] += 1
            elif tree is None:
                b.stats["parse_failures"] += 1
            else:
                try:
                    info = _extract(grammar[0], tree, rel)
                except Exception:  # noqa: BLE001 — one odd file must not lose the whole map
                    b.stats["parse_failures"] += 1
                    info = FileInfo(path=rel, language=lang_name, parsed=False)
                del tree
        b.stats["files_parsed" if info.parsed else "files_file_level"] += 1
        if info.parsed:
            languages[info.language] += 1
        b._file(rel, info)
    b.stats["languages"] = dict(sorted(languages.items()))
    b.stats["grammars_unavailable"] = sorted(missing)
    b.resolve_imports()
    b.resolve_calls_and_bases()
    b.link_tests()
    b.apply_bounds()
    nodes = b.finish()
    edges = sorted(b.edges.values(), key=lambda e: (e["kind"], e["source"], e["target"]))
    kinds = Counter(n["kind"] for n in nodes)
    b.stats.update(
        nodes=len(nodes), edges=len(edges), by_kind=dict(kinds),
        edges_by_kind=dict(Counter(e["kind"] for e in edges)),
        approximate_edges=sum(1 for e in edges if e["approximate"]),
        secret_like_files_skipped=walked["secret_like_files_skipped"],
        symlinks_skipped=walked["symlinks_skipped"],
    )  # fmt: skip
    truncated = {**b.truncated, "walk": walked["truncated"], "limits": {
        "files": limits.max_files, "symbols": limits.max_symbols, "edges": limits.max_edges,
        "file_bytes": 512 * 1024},
    }  # fmt: skip
    return GraphResult(nodes, edges, b.stats, truncated)
