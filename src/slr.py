"""SLR(1) parser construction.

Pipeline: LR(0) item-set closure -> canonical collection -> SLR ACTION/GOTO
table using FOLLOW sets.  The implementation records every conflict instead
of silently resolving it; for parsing, shift/reduce conflicts follow the
usual shift-preferred convention and reduce/reduce conflicts keep the
lower-numbered production.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .analysis import compute_follow, compute_nullable, compute_first
from .grammar_model import AUGMENTED_START, EOF, Grammar, Production

LR0Item = tuple[int, int]  # (production index, dot position)


@dataclass(frozen=True)
class Action:
    kind: str  # "shift", "reduce" or "accept"
    target: int | None = None

    def __str__(self) -> str:
        if self.kind == "shift":
            return f"s{self.target}"
        if self.kind == "reduce":
            return f"r{self.target}"
        return "acc"


@dataclass(frozen=True)
class Conflict:
    state: int
    symbol: str
    existing: Action
    incoming: Action

    @property
    def kind(self) -> str:
        if {self.existing.kind, self.incoming.kind} == {"shift", "reduce"}:
            return "shift/reduce"
        if self.existing.kind == self.incoming.kind == "reduce":
            return "reduce/reduce"
        return f"{self.existing.kind}/{self.incoming.kind}"

    def __str__(self) -> str:
        return (
            f"state {self.state}, lookahead {self.symbol!r}: "
            f"{self.existing} vs {self.incoming} ({self.kind})"
        )


@dataclass
class LR0Automaton:
    grammar: Grammar
    states: list[frozenset[LR0Item]]
    transitions: dict[tuple[int, str], int]
    state_index: dict[frozenset[LR0Item], int]

    def state_items(self, state: int) -> list[LR0Item]:
        return sorted(self.states[state])

    def format_state(self, state: int) -> str:
        lines = [f"I{state}:"]
        for prod_index, dot in sorted(self.states[state]):
            lines.append("    " + self.grammar.productions[prod_index].display(dot))
        return "\n".join(lines)

    def to_dot(self, title: str = "LR(0) automaton") -> str:
        lines = [
            "digraph LR0 {",
            f'  label="{title}";',
            "  rankdir=LR;",
            '  node [shape=box, fontname="Times New Roman", fontsize=10];',
            '  edge [fontname="Times New Roman", fontsize=9];',
        ]
        for i in range(len(self.states)):
            label = "\\l".join(
                self.grammar.productions[p].display(d).replace('"', "'")
                for p, d in sorted(self.states[i])
            )
            lines.append(f'  I{i} [label="I{i}:\\l{label}\\l"];')
        for (source, symbol), target in sorted(self.transitions.items()):
            lines.append(f'  I{source} -> I{target} [label="{symbol}"];')
        lines.append("}")
        return "\n".join(lines)


def closure_lr0(grammar: Grammar, items: frozenset[LR0Item] | set[LR0Item]) -> frozenset[LR0Item]:
    result = set(items)
    changed = True
    while changed:
        changed = False
        for prod_index, dot in list(result):
            production = grammar.productions[prod_index]
            if dot >= len(production.rhs):
                continue
            symbol = production.rhs[dot]
            if symbol not in grammar.nonterminals:
                continue
            for candidate in grammar.productions_for(symbol):
                item = (candidate.index, 0)
                if item not in result:
                    result.add(item)
                    changed = True
    return frozenset(result)


def goto_lr0(
    grammar: Grammar, items: frozenset[LR0Item], symbol: str
) -> frozenset[LR0Item]:
    moved = {
        (prod_index, dot + 1)
        for prod_index, dot in items
        if dot < len(grammar.productions[prod_index].rhs)
        and grammar.productions[prod_index].rhs[dot] == symbol
    }
    if not moved:
        return frozenset()
    return closure_lr0(grammar, moved)


def canonical_lr0(grammar: Grammar) -> LR0Automaton:
    start = closure_lr0(grammar, {(0, 0)})
    states: list[frozenset[LR0Item]] = [start]
    state_index: dict[frozenset[LR0Item], int] = {start: 0}
    transitions: dict[tuple[int, str], int] = {}

    queue = [0]
    while queue:
        state = queue.pop(0)
        items = states[state]
        symbols = sorted(
            {
                grammar.productions[p].rhs[d]
                for p, d in items
                if d < len(grammar.productions[p].rhs)
            }
        )
        for symbol in symbols:
            target = goto_lr0(grammar, items, symbol)
            if not target:
                continue
            if target not in state_index:
                state_index[target] = len(states)
                states.append(target)
                queue.append(state_index[target])
            transitions[(state, symbol)] = state_index[target]

    return LR0Automaton(grammar, states, transitions, state_index)


@dataclass
class SLRTable:
    grammar: Grammar
    automaton: LR0Automaton
    follow: dict[str, set[str]]
    action: dict[int, dict[str, Action]] = field(default_factory=dict)
    goto: dict[int, dict[str, int]] = field(default_factory=dict)
    conflicts: list[Conflict] = field(default_factory=list)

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
        # Deterministic resolution used only by the parser: shift wins over
        # reduce, and the lower-numbered production wins a reduce/reduce tie.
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
        action_entries = sum(len(row) for row in self.action.values())
        goto_entries = sum(len(row) for row in self.goto.values())
        return {
            "algorithm": "SLR(1)",
            "states": self.state_count,
            "productions": len(self.grammar.productions) - 1,
            "terminals": len(self.grammar.terminals),
            "nonterminals": len(self.grammar.nonterminals),
            "action_entries": action_entries,
            "goto_entries": goto_entries,
            "conflicts": len(self.conflicts),
            "conflict_details": [str(c) for c in self.conflicts],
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


def build_slr_table(grammar: Grammar) -> SLRTable:
    automaton = canonical_lr0(grammar)
    nullable = compute_nullable(grammar)
    first = compute_first(grammar, nullable)
    follow = compute_follow(grammar, nullable, first)

    table = SLRTable(grammar, automaton, follow)
    for state, items in enumerate(automaton.states):
        for prod_index, dot in sorted(items):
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
                    for lookahead in sorted(follow[production.lhs]):
                        table._set_action(
                            state, lookahead, Action("reduce", production.index)
                        )

        for symbol in sorted(grammar.nonterminals):
            target = automaton.transitions.get((state, symbol))
            if target is not None:
                table.goto.setdefault(state, {})[symbol] = target

    return table


def format_action_table(table: SLRTable, max_states: int | None = None) -> str:
    """Compact human-readable ACTION/GOTO listing used by CLI output."""

    lines = []
    state_count = table.state_count if max_states is None else min(max_states, table.state_count)
    for state in range(state_count):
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
