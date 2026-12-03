"""JavaScript / TypeScript (and TSX) symbols, imports and calls."""

from tree_sitter import Node

from app.services.repo_analyzer.code_graph import _ast as A
from app.services.repo_analyzer.code_graph.model import MAX_DECORATORS, FileInfo, ImportRef, Sym

FUNCTION_VALUES = {"arrow_function", "function_expression", "function", "generator_function"}
CLASS_TYPES = {"class_declaration", "abstract_class_declaration", "interface_declaration"}


def _call_name(node: Node) -> str | None:
    fn = node.child_by_field_name("function")
    if fn is None:
        return None
    if fn.type == "identifier":
        return A.text(fn)
    if fn.type == "member_expression":
        return A.text(fn.child_by_field_name("property"))
    return None


def _string_value(node: Node | None) -> str | None:
    if node is None or node.type not in {"string", "template_string"}:
        return None
    return "".join(A.text(c) for c in node.named_children if c.type == "string_fragment") or None


def _require(node: Node) -> ImportRef | None:
    """require('x') and dynamic import('x')."""
    fn = node.child_by_field_name("function")
    args = node.child_by_field_name("arguments")
    if fn is None or args is None or A.text(fn) not in {"require", "import"}:
        return None
    first = args.named_children[0] if args.named_children else None
    spec = _string_value(first)
    return ImportRef(spec=spec) if spec else None


def _scan(node: Node, info: FileInfo, calls: set[str]) -> None:
    for n in A.iter_nodes(node):
        if n.type == "call_expression":
            name = _call_name(n)
            if name and len(calls) < 120:
                calls.add(name)
            ref = _require(n)
            if ref:
                info.imports.append(ref)


def _import_statement(node: Node) -> ImportRef | None:
    spec = _string_value(node.child_by_field_name("source"))
    if not spec:
        return None
    names = []
    for n in A.iter_nodes(node):
        if n.type in {"import_specifier", "namespace_import"}:
            ident = n.child_by_field_name("name") or (
                n.named_children[0] if n.named_children else None
            )
            if ident is not None:
                names.append(A.text(ident))
        elif n.type == "identifier" and n.parent is not None and n.parent.type == "import_clause":
            names.append(A.text(n))
    return ImportRef(spec=spec, names=names)


def _leading_comment(node: Node) -> str | None:
    """First line of a comment sitting directly above the node (above its decorators too)."""
    sib = node.prev_named_sibling
    row = node.start_point[0]
    while sib is not None and sib.type == "decorator":
        row = sib.start_point[0]
        sib = sib.prev_named_sibling
    if sib is not None and sib.type == "comment" and sib.end_point[0] + 1 >= row:
        return A.comment_first_line(A.text(sib))
    return None


def _bases(node: Node) -> list[str]:
    out = []
    for n in A.iter_nodes(node, skip=lambda x: x.type == "class_body"):
        if n.type in {
            "identifier",
            "type_identifier",
            "member_expression",
            "nested_type_identifier",
        }:
            if n.parent is not None and n.parent.type in {
                "class_heritage", "extends_clause", "implements_clause", "extends_type_clause",
            }:  # fmt: skip
                out.append(A.text(n))
    return out


def _sym(
    kind: str, name: str, node: Node, parent: Sym | None, doc_node: Node, params: Node | None,
    decos: list[Node],
) -> Sym:  # fmt: skip
    texts = [A.squash(A.text(d).lstrip("@"), 120) for d in decos][:MAX_DECORATORS]
    return Sym(
        kind=kind,
        name=name,
        qname=f"{parent.qname}.{name}" if parent else name,
        line_start=node.start_point[0] + 1,
        line_end=node.end_point[0] + 1,
        signature=A.signature(params),
        decorators=texts,
        route=next((r for d in texts if (r := A.route_from(d))), None),
        doc=_leading_comment(doc_node),
        parent=parent.qname if parent else None,
    )


def _class(node: Node, doc_node: Node, parent: Sym | None, info: FileInfo) -> None:
    name = A.text(node.child_by_field_name("name"))
    if not name:
        return
    sym = _sym("class", name, node, parent, doc_node, None, [])
    sym.bases = _bases(node)
    info.symbols.append(sym)
    body = node.child_by_field_name("body")
    if body is None:
        return
    pending: list[Node] = []
    for member in body.named_children:
        if member.type == "decorator":
            pending.append(member)
        elif member.type in {"method_definition", "method_signature", "abstract_method_signature"}:
            mname = A.text(member.child_by_field_name("name"))
            if mname:
                m = _sym(
                    "method", mname, member, sym, member, member.child_by_field_name("parameters"),
                    pending,
                )  # fmt: skip
                _scan(member, info, m.calls)
                m.branches = A.branch_count(member)
                info.symbols.append(m)
            pending = []
        else:
            pending = []


def _declaration(node: Node, doc_node: Node, info: FileInfo) -> None:
    if node.type in {"function_declaration", "generator_function_declaration"}:
        name = A.text(node.child_by_field_name("name"))
        if name:
            s = _sym(
                "function", name, node, None, doc_node, node.child_by_field_name("parameters"), []
            )
            _scan(node, info, s.calls)
            s.branches = A.branch_count(node)
            info.symbols.append(s)
    elif node.type in CLASS_TYPES:
        _class(node, doc_node, None, info)
    elif node.type in {"lexical_declaration", "variable_declaration"}:
        for decl in node.named_children:
            if decl.type != "variable_declarator":
                continue
            value = decl.child_by_field_name("value")
            name_node = decl.child_by_field_name("name")
            if value is not None and name_node is not None and name_node.type == "identifier":
                if value.type in FUNCTION_VALUES:
                    params = value.child_by_field_name("parameters") or value.child_by_field_name(
                        "parameter"
                    )
                    s = _sym("function", A.text(name_node), decl, None, doc_node, params, [])
                    _scan(value, info, s.calls)
                    s.branches = A.branch_count(value)
                    info.symbols.append(s)
                    continue
            _scan(decl, info, info.calls)
    else:
        _scan(node, info, info.calls)


def extract(root: Node, path: str, language: str) -> FileInfo:
    info = FileInfo(path=path, language=language)
    for node in root.named_children:
        if node.type == "import_statement":
            ref = _import_statement(node)
            if ref:
                info.imports.append(ref)
        elif node.type == "export_statement":
            decl = node.child_by_field_name("declaration")
            source = _string_value(node.child_by_field_name("source"))
            if source:
                info.imports.append(ImportRef(spec=source))
            if decl is not None:
                _declaration(decl, node, info)
        elif node.type == "comment":
            continue
        else:
            _declaration(node, node, info)
    return info
