"""Go symbols (functions, methods, structs, interfaces), imports and calls."""

from tree_sitter import Node

from app.services.repo_analyzer.code_graph import _ast as A
from app.services.repo_analyzer.code_graph.model import FileInfo, ImportRef, Sym


def _call_name(node: Node) -> str | None:
    fn = node.child_by_field_name("function")
    if fn is None:
        return None
    if fn.type == "identifier":
        return A.text(fn)
    if fn.type == "selector_expression":
        return A.text(fn.child_by_field_name("field"))
    return None


def _doc(comments: list[Node], node: Node) -> str | None:
    """First line of the comment group that ends on the line above the node."""
    if comments and comments[-1].end_point[0] + 1 >= node.start_point[0]:
        return A.comment_first_line(A.text(comments[0]))
    return None


def _receiver(node: Node) -> str | None:
    recv = node.child_by_field_name("receiver")
    if recv is None:
        return None
    for n in A.iter_nodes(recv):
        if n.type == "type_identifier":
            return A.text(n)
    return None


def _import_specs(node: Node) -> list[ImportRef]:
    out = []
    for n in A.iter_nodes(node):
        if n.type == "import_spec":
            path = n.child_by_field_name("path")
            spec = "".join(A.text(c) for c in path.named_children) if path is not None else ""
            if spec:
                out.append(ImportRef(spec=spec))
    return out


def _types(node: Node, doc: str | None, info: FileInfo) -> None:
    for spec in node.named_children:
        if spec.type != "type_spec":
            continue
        name = A.text(spec.child_by_field_name("name"))
        body = spec.child_by_field_name("type")
        if not name or body is None or body.type not in {"struct_type", "interface_type"}:
            continue
        bases = []
        if body.type == "struct_type":
            for field in A.iter_nodes(body):
                if field.type == "field_declaration" and field.child_by_field_name("name") is None:
                    t = field.child_by_field_name("type")
                    bases.append(A.text(t).lstrip("*"))
        info.symbols.append(
            Sym(
                kind="class",
                name=name,
                qname=name,
                line_start=spec.start_point[0] + 1,
                line_end=spec.end_point[0] + 1,
                bases=bases,
                doc=doc,
            )  # fmt: skip
        )


def extract(root: Node, path: str) -> FileInfo:
    info = FileInfo(path=path, language="Go")
    comments: list[Node] = []
    for node in root.named_children:
        if node.type == "comment":
            if comments and comments[-1].end_point[0] + 1 < node.start_point[0]:
                comments = []
            comments.append(node)
            continue
        doc = _doc(comments, node)
        comments = []
        if node.type == "import_declaration":
            info.imports.extend(_import_specs(node))
        elif node.type == "type_declaration":
            _types(node, doc, info)
        elif node.type in {"function_declaration", "method_declaration"}:
            name = A.text(node.child_by_field_name("name"))
            if not name:
                continue
            recv = _receiver(node) if node.type == "method_declaration" else None
            sym = Sym(
                kind="method" if recv else "function",
                name=name,
                qname=f"{recv}.{name}" if recv else name,
                line_start=node.start_point[0] + 1,
                line_end=node.end_point[0] + 1,
                signature=A.signature(node.child_by_field_name("parameters")),
                doc=doc,
                parent=recv,
            )
            A.collect_calls(node, {"call_expression"}, _call_name, sym.calls)
            sym.branches = A.branch_count(node)
            info.symbols.append(sym)
        else:
            A.collect_calls(node, {"call_expression"}, _call_name, info.calls)
    return info
