"""LALR(1) table construction by merging canonical LR(1) states.

States with identical LR(0) cores are merged and their lookahead sets are
unioned.  This is the standard "merge the cores" construction; it is included
so that the report's comparison of SLR(1), LALR(1) and canonical LR(1) is
based on tables actually built by this implementation, not on textbook
claims alone.
"""

from __future__ import annotations

from .grammar_model import Grammar
from .lr1 import (
    LR1Automaton,
    LR1Table,
    build_table_from_lr1_automaton,
    canonical_lr1,
)


def merge_lalr(automaton: LR1Automaton) -> LR1Automaton:
    core_to_id: dict[frozenset[tuple[int, int]], int] = {}
    merged: list[set[tuple[int, int, str]]] = []
    state_to_merged: list[int] = []

    for state in automaton.states:
        core = frozenset((prod, dot) for prod, dot, _ in state)
        if core not in core_to_id:
            core_to_id[core] = len(merged)
            merged.append(set())
        merged_id = core_to_id[core]
        merged[merged_id] |= state
        state_to_merged.append(merged_id)

    transitions: dict[tuple[int, str], int] = {}
    for (source, symbol), target in automaton.transitions.items():
        merged_source = state_to_merged[source]
        merged_target = state_to_merged[target]
        key = (merged_source, symbol)
        if key in transitions and transitions[key] != merged_target:
            raise RuntimeError(
                "inconsistent LALR merge: a core has two targets on the same symbol"
            )
        transitions[key] = merged_target

    merged_states = [frozenset(state) for state in merged]
    state_index = {state: index for index, state in enumerate(merged_states)}
    return LR1Automaton(
        automaton.grammar,
        merged_states,
        transitions,
        state_index,
        automaton.first,
        automaton.nullable,
        label="LALR(1)",
    )


def build_lalr_table(grammar: Grammar) -> LR1Table:
    automaton = canonical_lr1(grammar)
    merged = merge_lalr(automaton)
    return build_table_from_lr1_automaton(merged, "LALR(1)")
