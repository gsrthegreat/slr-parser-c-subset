"""Table-driven shift/reduce parser and parse-tree construction."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .grammar_model import EOF, Grammar
from .lexer import Token


class ParseError(Exception):
    """A syntax error reported at a concrete input token."""

    def __init__(
        self,
        message: str,
        token: Token,
        expected: list[str] | None = None,
        state: int | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.token = token
        self.expected = expected or []
        self.state = state

    def __str__(self) -> str:
        location = f"line {self.token.line}, column {self.token.column}"
        if self.token.type == EOF:
            near = " at end of file"
        else:
            near = f" near {self.token.value!r}"
        expected = ""
        if self.expected:
            expected = "; expected one of: " + ", ".join(self.expected)
        state = f" (state {self.state})" if self.state is not None else ""
        return f"syntax error at {location}{state}: {self.message}{near}{expected}"


@dataclass
class Node:
    symbol: str
    children: list["Node"] = field(default_factory=list)
    token: Token | None = None

    @property
    def is_terminal(self) -> bool:
        return self.token is not None

    @property
    def label(self) -> str:
        if self.token is not None:
            if self.token.type == self.token.value:
                return self.token.value
            return f"{self.token.type} ({self.token.value})"
        if not self.children:
            return f"{self.symbol} (ε)"
        return self.symbol

    def pretty(self) -> str:
        lines: list[str] = []

        def walk(node: Node, prefix: str, is_last: bool, root: bool) -> None:
            if root:
                lines.append(node.label)
                child_prefix = ""
            else:
                lines.append(prefix + ("└── " if is_last else "├── ") + node.label)
                child_prefix = prefix + ("    " if is_last else "│   ")
            for index, child in enumerate(node.children):
                walk(child, child_prefix, index == len(node.children) - 1, False)

        walk(self, "", True, True)
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "label": self.label,
            "token": self.token.to_dict() if self.token else None,
            "children": [child.to_dict() for child in self.children],
        }

    def leaves(self) -> list[Token]:
        if self.token is not None:
            return [self.token]
        result: list[Token] = []
        for child in self.children:
            result.extend(child.leaves())
        return result


@dataclass
class TraceStep:
    step: int
    states: list[int]
    symbols: list[str]
    lookahead: str
    action: str
    remaining: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "states": list(self.states),
            "symbols": list(self.symbols),
            "lookahead": self.lookahead,
            "action": self.action,
            "remaining": self.remaining,
        }


@dataclass
class ParseResult:
    root: Node
    tokens: list[Token]
    trace: list[TraceStep] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "tokens": [token.to_dict() for token in self.tokens],
            "tree": self.root.to_dict(),
            "trace": [step.to_dict() for step in self.trace],
        }


def parse(tokens: list[Token], table: Any, collect_trace: bool = False) -> ParseResult:
    """Run the LR driver against ``table`` (SLR, LALR or canonical LR)."""

    if not tokens or tokens[-1].type != EOF:
        raise ValueError("token stream must end with the EOF token")

    grammar: Grammar = table.grammar
    states: list[int] = [0]
    nodes: list[Node] = []
    position = 0
    trace: list[TraceStep] = []
    step = 0
    max_steps = 100_000 + 200 * len(tokens)

    while True:
        step += 1
        if step > max_steps:
            raise RuntimeError("parser exceeded step limit; table may be malformed")

        state = states[-1]
        lookahead = tokens[position]
        action = table.action.get(state, {}).get(lookahead.type)

        if action is None:
            expected = sorted(table.action.get(state, {}))
            raise ParseError(
                "no ACTION entry for this token",
                lookahead,
                expected=expected,
                state=state,
            )

        if collect_trace:
            trace.append(
                TraceStep(
                    step=step,
                    states=list(states),
                    symbols=[node.symbol for node in nodes],
                    lookahead=lookahead.display(),
                    action=str(action),
                    remaining=len(tokens) - position,
                )
            )

        if action.kind == "shift":
            states.append(int(action.target))
            nodes.append(Node(lookahead.type, token=lookahead))
            position += 1
            continue

        if action.kind == "reduce":
            production = grammar.productions[int(action.target)]
            count = len(production.rhs)
            if count:
                if len(nodes) < count or len(states) <= count:
                    raise RuntimeError("parser stack underflow during reduce")
                children = nodes[-count:]
                del nodes[-count:]
                del states[-count:]
            else:
                children = []
            reduced = Node(production.lhs, children)
            goto_state = table.goto.get(states[-1], {}).get(production.lhs)
            if goto_state is None:
                raise RuntimeError(
                    f"missing GOTO[{states[-1]}][{production.lhs}] during reduce"
                )
            states.append(goto_state)
            nodes.append(reduced)
            continue

        if action.kind == "accept":
            if len(nodes) != 1:
                raise RuntimeError(
                    f"accept with {len(nodes)} symbols on the stack; expected 1"
                )
            return ParseResult(nodes[0], tokens, trace)

        raise RuntimeError(f"unknown parser action {action!r}")


def parse_source(source: str, table: Any, filename: str = "<source>") -> ParseResult:
    from .lexer import tokenize

    return parse(tokenize(source, filename), table, collect_trace=False)
