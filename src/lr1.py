"""Canonical LR(1) parser construction.

LR(1) items carry one lookahead terminal: ``(production, dot, lookahead)``.
Closure uses FIRST(beta a), where ``beta`` is the part of the right-hand side
after the dot.  The resulting automaton is the canonical LR(1) collection;
LALR(1) merging is implemented separately in :mod:`src.lalr`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .analysis import (
    compute_first,
    compute_follow,
    compute_nullable,
    first_sequence,
)
from .grammar_model import AUGMENTED_START, EOF, Grammar
from .slr import Action, Conflict

LR1Item = tuple[int, int, str]  # (production index, dot position, lookahead)


@dataclass
class LR1Automaton:
    grammar: Grammar
    states: list[frozenset[LR1Item]]
    transitions: dict[tuple[int, str], int]
    state_index: dict[frozenset[LR1Item], int]
    first: dict[str, set[str]]
    nullable: set[str]
    label: str = "LR(1)"

    def state_items(self, state: int) -> list[LR1Item]:
        return sorted(self.states[state], key=lambda item: (item[0], item[1], item[2]))

    def format_state(self, state: int) -> str:
        lines = [f"I{state}:"]
        for prod_index, dot, lookahead in self.state_items(state):
            lines.append(
                "    "
                + self.grammar.productions[prod_index].display(dot)
                + f", {lookahead}"
            )
        return "\n".join(lines)

    def core(self, state: int) -> frozenset[tuple[int, int]]:
        return frozenset((p, d) for p, d, _ in self.states[state])

    def to_dot(self, title: str = "LR(1) automaton") -> str:
        lines = [
            "digraph LR1 {",
            f'  label="{title}";',
            "  rankdir=LR;",
            '  node [shape=box, fontname="Times New Roman", fontsize=9];',
            '  edge [fontname="Times New Roman", fontsize=8];',
        ]
        for i, state in enumerate(self.states):
            label = "\\l".join(
                self.grammar.productions[p].display(d).replace('"', "'")
                + f", {la}"
                for p, d, la in self.state_items(i)
            )
            lines.append(f'  I{i} [label="I{i}:\\l{label}\\l"];')
        for (source, symbol), target in sorted(self.transitions.items()):
            lines.append(f'  I{source} -> I{target} [label="{symbol}"];')
        lines.append("}")
        return "\n".join(lines)


def closure_lr1(
    grammar: Grammar,
    items: frozenset[LR1Item] | set[LR1Item],
    first: dict[str, set[str]],
    nullable: set[str],
) -> frozenset[LR1Item]:
    result = set(items)
    changed = True
    while changed:
        changed = False
        for prod_index, dot, lookahead in list(result):
            production = grammar.productions[prod_index]
            if dot >= len(production.rhs):
                continue
            symbol = production.rhs[dot]
            if symbol not in grammar.nonterminals:
                continue
            beta = production.rhs[dot + 1 :]
            lookaheads, _ = first_sequence(
                grammar, beta + (lookahead,), first, nullable
            )
            for candidate in grammar.productions_for(symbol):
                for new_lookahead in lookaheads:
                    item = (candidate.index, 0, new_lookahead)
                    if item not in result:
                        result.add(item)
                        changed = True
    return frozenset(result)


def goto_lr1(
    grammar: Grammar,
    items: frozenset[LR1Item],
    symbol: str,
    first: dict[str, set[str]],
    nullable: set[str],
) -> frozenset[LR1Item]:
    moved = {
        (prod_index, dot + 1, lookahead)
        for prod_index, dot, lookahead in items
        if dot < len(grammar.productions[prod_index].rhs)
        and grammar.productions[prod_index].rhs[dot] == symbol
    }
    if not moved:
        return frozenset()
    return closure_lr1(grammar, moved, first, nullable)


def canonical_lr1(grammar: Grammar) -> LR1Automaton:
    nullable = compute_nullable(grammar)
    first = compute_first(grammar, nullable)
    start = closure_lr1(grammar, {(0, 0, EOF)}, first, nullable)
    states: list[frozenset[LR1Item]] = [start]
    state_index: dict[frozenset[LR1Item], int] = {start: 0}
    transitions: dict[tuple[int, str], int] = {}

    queue = [0]
    while queue:
        state = queue.pop(0)
        items = states[state]
        symbols = sorted(
            {
                grammar.productions[p].rhs[d]
                for p, d, _ in items
                if d < len(grammar.productions[p].rhs)
            }
        )
        for symbol in symbols:
            target = goto_lr1(grammar, items, symbol, first, nullable)
            if not target:
                continue
            if target not in state_index:
                state_index[target] = len(states)
                states.append(target)
                queue.append(state_index[target])
            transitions[(state, symbol)] = state_index[target]

    return LR1Automaton(
        grammar, states, transitions, state_index, first, nullable, label="LR(1)"
    )


@dataclass
class LR1Table:
    grammar: Grammar
    automaton: LR1Automaton
    action: dict[int, dict[str, Action]] = field(default_factory=dict)
    goto: dict[int, dict[str, int]] = field(default_factory=dict)
    conflicts: list[Conflict] = field(default_factory=list)
    algorithm: str = "LR(1)"

    @property
    def state_count(self) -> int:
        return len(self.automaton.states)

    def _set_action(self, state: int, symbol: str, incoming: Action) -> None:
        row = self.action.setdefault(state, {})
        existing = row.get(symbol)
        if existing is None:
            row[symbol] = incoming
            return
        if existing == incoming:
            return
        self.conflicts.append(Conflict(state, symbol, existing, incoming))
        if existing.kind == "reduce" and incoming.kind == "shift":
            row[symbol] = incoming
        elif existing.kind == "shift":
            return
        elif (
            existing.kind == "reduce"
            and incoming.kind == "reduce"
            and incoming.target is not None
            and existing.target is not None
            and incoming.target < existing.target
        ):
            row[symbol] = incoming

    def stats(self) -> dict[str, object]:
        return {
            "algorithm": self.algorithm,
            "states": self.state_count,
            "productions": len(self.grammar.productions) - 1,
            "terminals": len(self.grammar.terminals),
            "nonterminals": len(self.grammar.nonterminals),
            "action_entries": sum(len(row) for row in self.action.values()),
            "goto_entries": sum(len(row) for row in self.goto.values()),
            "conflicts": len(self.conflicts),
            "conflict_details": [str(c) for c in self.conflicts],
            "distinct_lr0_cores": len(
                {self.automaton.core(i) for i in range(self.state_count)}
            ),
        }

    def dump_table(self) -> str:
        terminals = sorted(t for t in self.grammar.terminals if t != EOF) + [EOF]
        nonterminals = sorted(self.grammar.nonterminals - {AUGMENTED_START})
        columns = terminals + nonterminals
        width = max(6, max(len(c) for c in columns) + 2)
        header = "State".ljust(7) + "".join(c.center(width) for c in columns)
        lines = [header, "-" * len(header)]
        for state in range(self.state_count):
            cells = []
            for column in columns:
                if column in self.grammar.nonterminals:
                    value = self.goto.get(state, {}).get(column)
                    cells.append(str(value) if value is not None else "")
                else:
                    action = self.action.get(state, {}).get(column)
                    cells.append(str(action) if action is not None else "")
            lines.append(str(state).ljust(7) + "".join(c.center(width) for c in cells))
        return "\n".join(lines)


def build_table_from_lr1_automaton(
    automaton: LR1Automaton, algorithm: str
) -> LR1Table:
    grammar = automaton.grammar
    table = LR1Table(grammar, automaton, algorithm=algorithm)
    for state, items in enumerate(automaton.states):
        for prod_index, dot, lookahead in sorted(
            items, key=lambda item: (item[0], item[1], item[2])
        ):
            production = grammar.productions[prod_index]
            if dot < len(production.rhs):
                symbol = production.rhs[dot]
                if symbol in grammar.terminals:
                    target = automaton.transitions.get((state, symbol))
                    if target is not None:
                        table._set_action(state, symbol, Action("shift", target))
            else:
                if production.lhs == AUGMENTED_START:
                    table._set_action(state, EOF, Action("accept"))
                else:
                    table._set_action(
                        state, lookahead, Action("reduce", production.index)
                    )

        for symbol in sorted(grammar.nonterminals):
            target = automaton.transitions.get((state, symbol))
            if target is not None:
                table.goto.setdefault(state, {})[symbol] = target
    return table


def build_lr1_table(grammar: Grammar) -> LR1Table:
    automaton = canonical_lr1(grammar)
    return build_table_from_lr1_automaton(automaton, "LR(1)")


def format_action_table(table: LR1Table, max_states: int | None = None) -> str:
    lines = []
    count = table.state_count if max_states is None else min(max_states, table.state_count)
    for state in range(count):
        actions = ", ".join(
            f"{symbol}:{action}"
            for symbol, action in sorted(table.action.get(state, {}).items())
        )
        gotos = ", ".join(
            f"{symbol}:{target}"
            for symbol, target in sorted(table.goto.get(state, {}).items())
        )
        lines.append(f"I{state:<3} ACTION {{{actions}}}  GOTO {{{gotos}}}")
    return "\n".join(lines)
