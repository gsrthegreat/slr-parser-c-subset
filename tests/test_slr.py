import unittest

from src.grammar_model import load_grammar
from src.slr import build_slr_table, canonical_lr0


class SLRTests(unittest.TestCase):
    def test_c_subset_slr_is_conflict_free(self):
        grammar = load_grammar("grammars/c_subset.bnf")
        table = build_slr_table(grammar)
        self.assertEqual(table.state_count, 67)
        self.assertEqual(len(table.conflicts), 0)
        self.assertEqual(table.stats()["action_entries"], 384)
        self.assertEqual(table.stats()["goto_entries"], 72)

    def test_classic_grammar_has_expected_shift_reduce_conflict(self):
        grammar = load_grammar("grammars/assignment_expr.bnf")
        table = build_slr_table(grammar)
        self.assertEqual(table.state_count, 10)
        self.assertEqual(len(table.conflicts), 1)
        conflict = table.conflicts[0]
        self.assertEqual(conflict.symbol, "=")
        self.assertEqual(conflict.kind, "shift/reduce")

    def test_lr1_not_lalr_grammar_has_reduce_reduce_conflicts(self):
        grammar = load_grammar("grammars/lr1_not_lalr.bnf")
        table = build_slr_table(grammar)
        self.assertEqual(table.state_count, 13)
        self.assertEqual(len(table.conflicts), 2)
        self.assertTrue(all(c.kind == "reduce/reduce" for c in table.conflicts))

    def test_lr0_closure_adds_all_nonterminal_productions(self):
        grammar = load_grammar("grammars/assignment_expr.bnf")
        automaton = canonical_lr0(grammar)
        first_state = automaton.states[0]
        # $accept -> . S, S -> . L = R, S -> . R, L -> . * R, L -> . id
        self.assertIn((0, 0), first_state)
        self.assertIn((1, 0), first_state)
        self.assertIn((2, 0), first_state)
        self.assertIn((3, 0), first_state)
        self.assertIn((4, 0), first_state)

    def test_table_dump_contains_header_and_accept(self):
        grammar = load_grammar("grammars/assignment_expr.bnf")
        table = build_slr_table(grammar)
        dumped = table.dump_table()
        self.assertIn("State", dumped)
        self.assertIn("acc", dumped)


if __name__ == "__main__":
    unittest.main()
