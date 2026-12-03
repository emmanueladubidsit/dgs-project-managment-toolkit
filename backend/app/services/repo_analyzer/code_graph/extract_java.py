"""Java symbols (classes, interfaces, enums, records, methods), imports and calls."""

from tree_sitter import Node

from app.services.repo_analyzer.code_graph import _ast as A
from app.services.repo_analyzer.code_graph.model import MAX_DECORATORS, FileInfo, ImportRef, Sym

TYPE_NODES = {
    "class_declaration", "interface_declaration", "enum_declaration", "record_declaration",
    "annotation_type_declaration",
}  # fmt: skip
MEMBER_NODES = {"method_declaration", "constructor_declaration"}


def _call_name(node: Node) -> str | None:
    if node.type == "method_invocation":
        return A.text(node.child_by_field_name("name"))
    return A.text(node.child_by_field_name("type")).split("<")[0] or None


def _annotations(node: Node) -> list[str]:
    for child in node.named_children:
        if child.type == "modifiers":
            return [
                A.squash(A.text(a).lstrip("@"), 120)
                for a in child.named_children
                if a.type in {"annotation", "marker_annotation"}
            ][:MAX_DECORATORS]
    return []


def _doc(node: Node) -> str | None:
    sib = node.prev_named_sibling
    if sib is not None and sib.type in {"block_comment", "line_comment"}:
        if sib.end_point[0] + 1 >= node.start_point[0]:
            return A.comment_first_line(A.text(sib))
    return None


def _names_in(node: Node | None) -> list[str]:
    if node is None:
        return []
    return [
        A.text(n).split("<")[0]
        for n in A.iter_nodes(node)
        if n.type == "type_identifier" and n.parent is not None and n.parent.type != "generic_type"
    ] + [
        A.text(n.named_children[0])
        for n in A.iter_nodes(node)
        if n.type == "generic_type" and n.named_children
    ]


def _type(node: Node, parent: Sym | None, info: FileInfo) -> None:
    name = A.text(node.child_by_field_name("name"))
    if not name:
        return
    decos = _annotations(node)
    bases = _names_in(node.child_by_field_name("superclass")) + _names_in(
        node.child_by_field_name("interfaces")
    )
    for child in node.named_children:
        if child.type == "extends_interfaces":
            bases += _names_in(child)
    sym = Sym(
        kind="class", name=name, qname=f"{parent.qname}.{name}" if parent else name,
        line_start=node.start_point[0] + 1, line_end=node.end_point[0] + 1, decorators=decos,
        route=next((r for d in decos if (r := A.route_from(d))), None), bases=bases,
        doc=_doc(node), parent=parent.qname if parent else None,
    )  # fmt: skip
    info.symbols.append(sym)
    body = node.child_by_field_name("body")
    if body is None:
        return
    for member in body.named_children:
        if member.type in MEMBER_NODES:
            mname = A.text(member.child_by_field_name("name"))
            mdecos = _annotations(member)
            m = Sym(
                kind="method", name=mname, qname=f"{sym.qname}.{mname}",
                line_start=member.start_point[0] + 1, line_end=member.end_point[0] + 1,
                signature=A.signature(member.child_by_field_name("parameters")),
                decorators=mdecos, route=next((r for d in mdecos if (r := A.route_from(d))), None),
                doc=_doc(member), parent=sym.qname,
            )  # fmt: skip
            A.collect_calls(
                member, {"method_invocation", "object_creation_expression"}, _call_name, m.calls
            )
            m.branches = A.branch_count(member)
            info.symbols.append(m)
        elif member.type in TYPE_NODES:
            _type(member, sym, info)


def extract(root: Node, path: str) -> FileInfo:
    info = FileInfo(path=path, language="Java")
    for node in root.named_children:
        if node.type == "import_declaration":
            ident = next(
                (c for c in node.named_children if c.type in {"scoped_identifier", "identifier"}),
                None,
            )
            if ident is not None:
                info.imports.append(ImportRef(spec=A.text(ident)))
        elif node.type in TYPE_NODES:
            _type(node, None, info)
    return info
