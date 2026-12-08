"""Convert a concrete parse tree into a compact abstract syntax tree.

The parser itself produces a faithful parse tree, including punctuation and
the left-recursive list structure.  The AST builder removes punctuation and
flattens statement lists so that execution results are easier to read.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .parser import Node


@dataclass
class AstNode:
    kind: str
    value: Any = None
    children: list["AstNode"] = field(default_factory=list)

    def pretty(self) -> str:
        lines: list[str] = []

        def label(node: AstNode) -> str:
            if node.value is None:
                return node.kind
            return f"{node.kind} {node.value}"

        def walk(node: AstNode, prefix: str, is_last: bool, root: bool) -> None:
            if root:
                lines.append(label(node))
                child_prefix = ""
            else:
                lines.append(prefix + ("└── " if is_last else "├── ") + label(node))
                child_prefix = prefix + ("    " if is_last else "│   ")
            for index, child in enumerate(node.children):
                walk(child, child_prefix, index == len(node.children) - 1, False)

        walk(self, "", True, True)
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "value": self.value,
            "children": [child.to_dict() for child in self.children],
        }


def _token_value(node: Node) -> str:
    if node.token is None:
        raise ValueError(f"expected terminal node, got {node.symbol}")
    return node.token.value


def _flatten_stmt_list(node: Node) -> list[AstNode]:
    if node.symbol != "StmtList":
        raise ValueError(f"expected StmtList, got {node.symbol}")
    if not node.children:
        return []
    return _flatten_stmt_list(node.children[0]) + [_build(node.children[1])]


def _build_expr(node: Node) -> AstNode:
    if node.symbol in {"Expr", "Rel", "Add", "Term"}:
        if len(node.children) == 1:
            return _build_expr(node.children[0])
        operator = node.children[1].symbol
        return AstNode("BinOp", operator, [_build_expr(node.children[0]), _build_expr(node.children[2])])
    if node.symbol == "Factor":
        if len(node.children) == 3:  # ( Expr )
            return _build_expr(node.children[1])
        child = node.children[0]
        if child.symbol == "id":
            return AstNode("Var", _token_value(child))
        if child.symbol == "num":
            return AstNode("Num", int(_token_value(child)))
    raise ValueError(f"unexpected expression node {node.symbol}")


def _build(node: Node) -> AstNode:
    symbol = node.symbol
    if symbol == "Program":
        return AstNode("Program", children=_flatten_stmt_list(node.children[0]))
    if symbol == "Stmt":
        return _build(node.children[0])
    if symbol == "Block":
        return AstNode("Block", children=_flatten_stmt_list(node.children[1]))
    if symbol == "Decl":
        return AstNode("Decl", _token_value(node.children[1]))
    if symbol == "Assign":
        return AstNode("Assign", _token_value(node.children[0]), [_build_expr(node.children[2])])
    if symbol == "IfStmt":
        condition = _build_expr(node.children[2])
        then_block = _build(node.children[4])
        else_block = _build(node.children[5]) if node.children[5].children else None
        children = [condition, then_block] + ([else_block] if else_block else [])
        return AstNode("If", children=children)
    if symbol == "ElseOpt":
        return _build(node.children[1])
    if symbol == "WhileStmt":
        return AstNode(
            "While",
            children=[_build_expr(node.children[2]), _build(node.children[4])],
        )
    if symbol == "PrintStmt":
        return AstNode("Print", children=[_build_expr(node.children[2])])
    if symbol in {"Expr", "Rel", "Add", "Term", "Factor"}:
        return _build_expr(node)
    if symbol == "id":
        return AstNode("Var", _token_value(node))
    if symbol == "num":
        return AstNode("Num", int(_token_value(node)))
    raise ValueError(f"unexpected parse-tree node {symbol}")


def build_ast(root: Node) -> AstNode:
    if root.symbol != "Program":
        raise ValueError(f"expected Program root, got {root.symbol}")
    return _build(root)
