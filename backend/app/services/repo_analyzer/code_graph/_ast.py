"""Small helpers over tree-sitter nodes shared by the extractors."""

import re
from collections.abc import Callable, Iterator

from tree_sitter import Node

from app.services.repo_analyzer.code_graph.model import (
    DOC_LIMIT,
    MAX_CALLS_PER_SYMBOL,
    SIGNATURE_LIMIT,
)

ROUTE_VERBS = {"get", "post", "put", "delete", "patch", "head", "options"}


def text(node: Node | None) -> str:
    return node.text.decode("utf-8", "replace") if node is not None and node.text else ""


def squash(value: str, limit: int) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    return value if len(value) <= limit else value[: limit - 1] + "…"


_OPEN, _CLOSE = "([{", ")]}"


def strip_defaults(params: str) -> str:
    """Remove default VALUES (`= value`) from a parameter list, keeping names and annotations:
    defaults are where credentials hide (`def f(key='sk-...')`). Operators such as `=>`, `==`,
    `<=`, `>=` and `!=` are not defaults. Quotes and brackets are tracked so a comma inside a
    value does not end it."""
    out: list[str] = []
    i, n = 0, len(params)
    while i < n:
        ch = params[i]
        prev = params[i - 1] if i else ""
        nxt = params[i + 1] if i + 1 < n else ""
        if ch in "\"'`":  # a quoted annotation such as Literal["a=b"] is copied as it is
            j = i + 1
            while j < n and params[j] != ch:
                j += 2 if params[j] == "\\" else 1
            out.append(params[i : j + 1])
            i = j + 1
            continue
        if ch == "=" and nxt not in "=>" and prev not in "=!<>":
            while out and out[-1] == " ":
                out.pop()
            depth, quote = 0, ""
            i += 1
            while i < n:
                c = params[i]
                if quote:
                    if c == "\\":
                        i += 1
                    elif c == quote:
                        quote = ""
                elif c in "\"'`":
                    quote = c
                elif c in _OPEN:
                    depth += 1
                elif c in _CLOSE:
                    if depth == 0:
                        break
                    depth -= 1
                elif c == "," and depth == 0:
                    break
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def signature(node: Node | None) -> str:
    return squash(strip_defaults(text(node)), SIGNATURE_LIMIT)


def first_line(raw: str) -> str | None:
    """The first non-empty line of a docstring or comment — never more."""
    for line in raw.splitlines():
        line = line.strip().strip("\"'`").strip()
        if line:
            return squash(line, DOC_LIMIT)
    return None


def comment_first_line(raw: str) -> str | None:
    """First meaningful line of a // , # or /** */ comment (tags such as @param are skipped)."""
    for line in raw.splitlines():
        line = re.sub(r"^\s*(/\*+|\*+/?|//+!?|#+)\s?", "", line).strip()
        line = re.sub(r"\*+/\s*$", "", line).strip()
        if line and not line.startswith("@"):
            return squash(line, DOC_LIMIT)
    return None


def route_from(text_value: str) -> str | None:
    """'GET /items' from decorators/annotations such as @app.get("/items"), @Get('items') or
    @GetMapping("/items"). Returns None when it does not look like a web route."""
    m = re.match(
        r"@?(?:[\w.]+\.)?(?P<verb>get|post|put|delete|patch|head|options|route|api_route|"
        r"websocket|(?:Get|Post|Put|Delete|Patch|Request)(?:Mapping)?)\s*\((?P<args>.*)\)\s*$",
        text_value.strip(),
        re.S,
    )
    if not m:
        return None
    verb = m["verb"].lower().removesuffix("mapping")
    args = m["args"]
    path_match = re.search(r"""["']([^"']*)["']""", args)
    path = path_match.group(1) if path_match else ""
    if verb in {"route", "api_route", "request"}:
        methods = re.search(r"methods\s*=\s*\[([^\]]*)\]", args) or re.search(
            r"RequestMethod\.(\w+)", args
        )
        found = re.findall(r"[A-Za-z]+", methods.group(1)) if methods else []
        verb = "/".join(x.upper() for x in found) if found else "ANY"
    elif verb in ROUTE_VERBS or verb == "websocket":
        verb = verb.upper()
    else:
        return None
    if not path.startswith("/"):
        path = "/" + path
    return f"{verb} {path}"


def iter_nodes(root: Node, skip: Callable[[Node], bool] | None = None) -> Iterator[Node]:
    """Depth-first walk without recursion; `skip(node)` prunes a whole subtree."""
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        if skip and skip(node):
            continue
        stack.extend(reversed(node.children))


def collect_calls(
    root: Node, call_types: set[str], name_of: Callable[[Node], str | None], into: set[str]
) -> None:
    for node in iter_nodes(root):
        if node.type in call_types and len(into) < MAX_CALLS_PER_SYMBOL:
            name = name_of(node)
            if name:
                into.add(name)


# Decision points counted for cyclomatic complexity, across the supported grammars (a type that
# a grammar does not have simply never matches).
BRANCH_TYPES = {
    "if_statement", "elif_clause", "for_statement", "for_in_statement", "enhanced_for_statement",
    "while_statement", "do_statement", "except_clause", "catch_clause", "case_clause",
    "switch_case", "expression_case", "type_case", "communication_case", "switch_label",
    "conditional_expression", "ternary_expression", "boolean_operator", "for_in_clause",
    "if_clause",
}  # fmt: skip
LOGICAL_OPERATORS = {"&&", "||", "??"}
FUNCTION_TYPES = {
    "function_definition", "function_declaration", "method_definition", "method_declaration",
    "arrow_function", "function_expression", "function", "generator_function",
    "generator_function_declaration", "lambda", "func_literal", "lambda_expression",
}  # fmt: skip


def branch_count(node: Node) -> int:
    """Number of decision points in a function (nested functions are not counted). Only a count
    is kept: no text from the body is stored."""
    count = 0
    for n in iter_nodes(node, skip=lambda x: x is not node and x.type in FUNCTION_TYPES):
        if n is not node and n.type in FUNCTION_TYPES:
            continue
        if n.type in BRANCH_TYPES:
            count += 1
        elif n.type == "binary_expression":
            op = n.child_by_field_name("operator")
            if op is not None and text(op) in LOGICAL_OPERATORS:
                count += 1
    return count
