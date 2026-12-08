"""Representation and loading of context-free grammars.

The project uses a deliberately small BNF dialect:

    %start Program
    Program : StmtList
    StmtList : StmtList Stmt | %empty

Each production occupies one line.  ``|`` separates alternatives and
``%empty`` denotes the empty right-hand side.  Any right-hand-side symbol
that is not defined as a left-hand side is treated as a terminal.  The
grammar is automatically augmented with ``$accept -> start`` so that the
LR algorithms have a unique accepting production.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

AUGMENTED_START = "$accept"
EOF = "$"
EPSILON = "ε"


class GrammarError(ValueError):
    """Raised when a grammar file is malformed or inconsistent."""


@dataclass(frozen=True)
class Production:
    index: int
    lhs: str
    rhs: tuple[str, ...]

    def __str__(self) -> str:
        body = " ".join(self.rhs) if self.rhs else EPSILON
        return f"{self.lhs} -> {body}"

    def display(self, dot: int | None = None) -> str:
        if dot is None:
            return str(self)
        rhs = list(self.rhs)
        rhs.insert(dot, "·")
        return f"{self.lhs} -> {' '.join(rhs)}"


class Grammar:
    """An augmented context-free grammar."""

    def __init__(self, start: str, raw_productions: Iterable[tuple[str, tuple[str, ...]]]):
        raw = list(raw_productions)
        if not raw:
            raise GrammarError("grammar contains no productions")
        lhs_symbols = {lhs for lhs, _ in raw}
        if start not in lhs_symbols:
            raise GrammarError(f"start symbol {start!r} has no production")
        if AUGMENTED_START in lhs_symbols:
            raise GrammarError(f"{AUGMENTED_START!r} is reserved for the augmented start")

        self.start = start
        self.productions: list[Production] = [
            Production(0, AUGMENTED_START, (start,))
        ]
        for i, (lhs, rhs) in enumerate(raw, start=1):
            if not lhs:
                raise GrammarError("empty left-hand side")
            if any(not sym for sym in rhs):
                raise GrammarError(f"empty symbol in production {lhs}")
            self.productions.append(Production(i, lhs, tuple(rhs)))

        self.nonterminals: set[str] = {p.lhs for p in self.productions}
        self.terminals: set[str] = set()
        for p in self.productions:
            for sym in p.rhs:
                if sym not in self.nonterminals:
                    self.terminals.add(sym)
        self.terminals.add(EOF)

        if EOF in self.nonterminals:
            raise GrammarError(f"{EOF!r} cannot be a nonterminal")

        self.prod_by_lhs: dict[str, list[Production]] = {
            nt: [] for nt in self.nonterminals
        }
        for p in self.productions:
            self.prod_by_lhs[p.lhs].append(p)

        # Symbols in a stable order for deterministic automaton construction.
        self.symbols: tuple[str, ...] = tuple(
            sorted(self.nonterminals | (self.terminals - {EOF}))
        )

    @property
    def start_production(self) -> Production:
        return self.productions[0]

    def is_nonterminal(self, symbol: str) -> bool:
        return symbol in self.nonterminals

    def is_terminal(self, symbol: str) -> bool:
        return symbol in self.terminals

    def productions_for(self, nonterminal: str) -> list[Production]:
        return self.prod_by_lhs.get(nonterminal, [])

    def summary(self) -> dict[str, object]:
        return {
            "start": self.start,
            "productions": len(self.productions) - 1,
            "nonterminals": sorted(self.nonterminals - {AUGMENTED_START}),
            "terminals": sorted(self.terminals - {EOF}),
            "augmented_production": str(self.start_production),
        }


def parse_bnf(text: str, source: str = "<string>") -> Grammar:
    """Parse the project's line-oriented BNF dialect."""

    start: str | None = None
    productions: list[tuple[str, tuple[str, ...]]] = []

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.lower().startswith("%start"):
            parts = line.split()
            if len(parts) != 2:
                raise GrammarError(f"{source}:{lineno}: expected '%start SYMBOL'")
            if start is not None:
                raise GrammarError(f"{source}:{lineno}: duplicate %start directive")
            start = parts[1]
            continue
        if ":" not in line:
            raise GrammarError(
                f"{source}:{lineno}: expected 'LHS : RHS' or '%start SYMBOL'"
            )
        lhs, rhs_text = line.split(":", 1)
        lhs = lhs.strip()
        if not lhs or any(ch.isspace() for ch in lhs):
            raise GrammarError(f"{source}:{lineno}: invalid left-hand side {lhs!r}")
        alternatives = rhs_text.split("|")
        for alt in alternatives:
            tokens = alt.split()
            if tokens in ([], ["%empty"]):
                tokens = []
            elif "%empty" in tokens:
                raise GrammarError(
                    f"{source}:{lineno}: %empty must stand alone in an alternative"
                )
            productions.append((lhs, tuple(tokens)))

    if start is None:
        raise GrammarError(f"{source}: missing %start directive")
    return Grammar(start, productions)


def load_grammar(path: str | Path) -> Grammar:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise GrammarError(f"cannot read grammar {path}: {exc}") from exc
    return parse_bnf(text, str(path))
