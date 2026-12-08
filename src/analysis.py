"""Nullable, FIRST and FOLLOW analysis.

All three computations are least fixed points over the grammar's production
set.  ``first_sequence`` is used by canonical LR(1) closure; ``follow`` is
used by SLR(1) reduce actions.
"""

from __future__ import annotations

from .grammar_model import EOF, Grammar


def compute_nullable(grammar: Grammar) -> set[str]:
    nullable: set[str] = set()
    changed = True
    while changed:
        changed = False
        for production in grammar.productions:
            if production.lhs in nullable:
                continue
            if all(symbol in nullable for symbol in production.rhs):
                nullable.add(production.lhs)
                changed = True
    return nullable


def compute_first(grammar: Grammar, nullable: set[str] | None = None) -> dict[str, set[str]]:
    if nullable is None:
        nullable = compute_nullable(grammar)
    first: dict[str, set[str]] = {nt: set() for nt in grammar.nonterminals}
    for terminal in grammar.terminals:
        first[terminal] = {terminal}

    changed = True
    while changed:
        changed = False
        for production in grammar.productions:
            target = first[production.lhs]
            before = len(target)
            for symbol in production.rhs:
                target |= first[symbol]
                if symbol not in nullable:
                    break
            if len(target) != before:
                changed = True
    return first


def first_sequence(
    grammar: Grammar,
    sequence: tuple[str, ...],
    first: dict[str, set[str]],
    nullable: set[str],
) -> tuple[set[str], bool]:
    """Return FIRST(sequence) and whether the whole sequence is nullable."""

    result: set[str] = set()
    for symbol in sequence:
        result |= first[symbol]
        if symbol not in nullable:
            return result, False
    return result, True


def compute_follow(
    grammar: Grammar,
    nullable: set[str] | None = None,
    first: dict[str, set[str]] | None = None,
) -> dict[str, set[str]]:
    if nullable is None:
        nullable = compute_nullable(grammar)
    if first is None:
        first = compute_first(grammar, nullable)

    follow: dict[str, set[str]] = {nt: set() for nt in grammar.nonterminals}
    follow[grammar.start].add(EOF)

    changed = True
    while changed:
        changed = False
        for production in grammar.productions:
            for index, symbol in enumerate(production.rhs):
                if symbol not in grammar.nonterminals:
                    continue
                beta = production.rhs[index + 1 :]
                first_beta, beta_nullable = first_sequence(
                    grammar, beta, first, nullable
                )
                before = len(follow[symbol])
                follow[symbol] |= first_beta
                if beta_nullable:
                    follow[symbol] |= follow[production.lhs]
                if len(follow[symbol]) != before:
                    changed = True
    return follow


def format_sets(sets: dict[str, set[str]], nonterminals: list[str] | None = None) -> str:
    keys = nonterminals if nonterminals is not None else sorted(sets)
    lines = []
    for key in keys:
        values = ", ".join(sorted(sets.get(key, set()))) or "∅"
        lines.append(f"{key:12s} = {{ {values} }}")
    return "\n".join(lines)
