import unittest

from src.grammar_model import load_grammar
from src.lalr import build_lalr_table
from src.lr1 import build_lr1_table, canonical_lr1


class LR1Tests(unittest.TestCase):
    def test_c_subset_lr1_is_conflict_free(self):
        grammar = load_grammar("grammars/c_subset.bnf")
        table = build_lr1_table(grammar)
        self.assertEqual(table.state_count, 128)
        self.assertEqual(len(table.conflicts), 0)
        self.assertEqual(table.stats()["distinct_lr0_cores"], 67)

    def test_classic_grammar_is_lr1(self):
        grammar = load_grammar("grammars/assignment_expr.bnf")
        table = build_lr1_table(grammar)
        self.assertEqual(table.state_count, 14)
        self.assertEqual(len(table.conflicts), 0)

    def test_lr1_not_lalr_grammar_is_lr1(self):
        grammar = load_grammar("grammars/lr1_not_lalr.bnf")
        table = build_lr1_table(grammar)
        self.assertEqual(table.state_count, 14)
        self.assertEqual(len(table.conflicts), 0)

    def test_lalr_merges_cores_and_reintroduces_conflict(self):
        grammar = load_grammar("grammars/lr1_not_lalr.bnf")
        lalr = build_lalr_table(grammar)
        self.assertEqual(lalr.state_count, 13)
        self.assertEqual(len(lalr.conflicts), 2)
        self.assertTrue(all(c.kind == "reduce/reduce" for c in lalr.conflicts))

    def test_classic_grammar_is_lalr(self):
        grammar = load_grammar("grammars/assignment_expr.bnf")
        lalr = build_lalr_table(grammar)
        self.assertEqual(lalr.state_count, 10)
        self.assertEqual(len(lalr.conflicts), 0)

    def test_canonical_lr1_state_contains_lookaheads(self):
        grammar = load_grammar("grammars/assignment_expr.bnf")
        automaton = canonical_lr1(grammar)
        self.assertEqual(automaton.label, "LR(1)")
        self.assertTrue(any(len({la for _, _, la in state}) > 1 for state in automaton.states))


if __name__ == "__main__":
    unittest.main()
