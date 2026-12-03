"""Python symbols, imports and calls from a tree-sitter parse. Bodies are scanned only to find
call names and imports; nothing from a body is stored."""

from tree_sitter import Node

from app.services.repo_analyzer.code_graph import _ast as A
from app.services.repo_analyzer.code_graph.model import MAX_DECORATORS, FileInfo, ImportRef, Sym

COMPOUND = {
    "if_statement", "try_statement", "with_statement", "for_statement", "while_statement",
    "block", "elif_clause", "else_clause", "except_clause", "except_group_clause",
    "finally_clause", "match_statement", "case_clause",
}  # fmt: skip


def _call_name(node: Node) -> str | None:
    fn = node.child_by_field_name("function")
    if fn is None:
        return None
    if fn.type == "identifier":
        return A.text(fn)
    if fn.type == "attribute":
        return A.text(fn.child_by_field_name("attribute"))
    return None


def _docstring(body: Node | None) -> str | None:
    if body is None:
        return None
    for child in body.named_children:
        if child.type == "comment":
            continue
        if child.type == "expression_statement" and child.named_children:
            inner = child.named_children[0]
            if inner.type == "string":
                content = "".join(
                    A.text(c) for c in inner.named_children if c.type == "string_content"
                )
                return A.first_line(content)
        return None
    return None


def _import_refs(node: Node) -> list[ImportRef]:
    if node.type == "import_statement":
        out = []
        for child in node.named_children:
            target = child.child_by_field_name("name") if child.type == "aliased_import" else child
            if target is not None and target.type == "dotted_name":
                out.append(ImportRef(spec=A.text(target)))
        return out
    module = node.child_by_field_name("module_name")
    if module is None:
        return []
    spec, level = A.text(module), 0
    if module.type == "relative_import":
        raw = A.text(module)
        level = len(raw) - len(raw.lstrip("."))
        spec = raw.lstrip(".")
    names = []
    for child in node.children_by_field_name("name"):
        target = child.child_by_field_name("name") if child.type == "aliased_import" else child
        if target is not None:
            names.append(A.text(target))
    return [ImportRef(spec=spec, names=names, level=level)]


def _scan_body(node: Node, info: FileInfo, calls: set[str]) -> None:
    """Collect call names (into `calls`) and any imports inside a body."""
    for n in A.iter_nodes(node):
        if n.type == "call":
            name = _call_name(n)
            if name:
                calls.add(name)
        elif n.type in {"import_statement", "import_from_statement"}:
            info.imports.extend(_import_refs(n))


def _route(decorators: list[str]) -> str | None:
    return next((r for d in decorators if (r := A.route_from(d))), None)


def _symbol(node: Node, decos: list[Node], parent: Sym | None, info: FileInfo) -> Sym | None:
    name_node = node.child_by_field_name("name")
    if name_node is None:
        return None
    name = A.text(name_node)
    is_class = node.type == "class_definition"
    kind = "class" if is_class else ("method" if parent else "function")
    texts = [A.squash(A.text(d).lstrip("@"), 120) for d in decos][:MAX_DECORATORS]
    bases = []
    if is_class:
        sup = node.child_by_field_name("superclasses")
        if sup is not None:
            bases = [A.text(c) for c in sup.named_children if c.type in {"identifier", "attribute"}]
    sym = Sym(
        kind=kind,
        name=name,
        qname=f"{parent.qname}.{name}" if parent else name,
        line_start=(decos[0] if decos else node).start_point[0] + 1,
        line_end=node.end_point[0] + 1,
        signature="" if is_class else A.signature(node.child_by_field_name("parameters")),
        decorators=texts,
        route=_route([A.text(d) for d in decos]),
        bases=bases,
        doc=_docstring(node.child_by_field_name("body")),
        parent=parent.qname if parent else None,
    )
    body = node.child_by_field_name("body")
    if body is not None and not is_class:
        _scan_body(body, info, sym.calls)
        sym.branches = A.branch_count(body)
    return sym


def _scan_block(node: Node, parent: Sym | None, info: FileInfo, depth: int = 0) -> None:
    if depth > 40:
        return
    for child in node.named_children:
        decos: list[Node] = []
        target = child
        if child.type == "decorated_definition":
            decos = [c for c in child.named_children if c.type == "decorator"]
            target = child.child_by_field_name("definition") or child
        if target.type in {"function_definition", "class_definition"}:
            sym = _symbol(target, decos, parent, info)
            if sym is None:
                continue
            info.symbols.append(sym)
            if target.type == "class_definition":
                body = target.child_by_field_name("body")
                if body is not None:
                    _scan_block(body, sym, info, depth + 1)
        elif child.type in {"import_statement", "import_from_statement"}:
            info.imports.extend(_import_refs(child))
        elif child.type in COMPOUND:
            _scan_block(child, parent, info, depth + 1)
        elif parent is None:
            _scan_body(child, info, info.calls)


def extract(root: Node, path: str) -> FileInfo:
    info = FileInfo(path=path, language="Python")
    _scan_block(root, None, info)
    return info
