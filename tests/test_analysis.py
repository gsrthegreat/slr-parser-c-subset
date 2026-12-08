import unittest

from src.analysis import compute_first, compute_follow, compute_nullable
from src.grammar_model import load_grammar, parse_bnf


class AnalysisTests(unittest.TestCase):
    def test_nullable_first_follow_on_small_grammar(self):
        grammar = parse_bnf(
            """
            %start S
            S : A B
            A : a | %empty
            B : b
            """
        )
        nullable = compute_nullable(grammar)
        # B -> b is not nullable, so S and $accept are not nullable.
        self.assertEqual(nullable, {"A"})
        first = compute_first(grammar, nullable)
        self.assertEqual(first["A"], {"a"})
        self.assertEqual(first["S"], {"a", "b"})
        follow = compute_follow(grammar, nullable, first)
        self.assertEqual(follow["A"], {"b"})
        self.assertEqual(follow["B"], {"$"})

    def test_classic_grammar_follow_sets(self):
        grammar = load_grammar("grammars/assignment_expr.bnf")
        nullable = compute_nullable(grammar)
        first = compute_first(grammar, nullable)
        follow = compute_follow(grammar, nullable, first)
        self.assertEqual(follow["L"], {"=", "$"})
        self.assertEqual(follow["R"], {"=", "$"})
        self.assertEqual(first["S"], {"*", "id"})

    def test_c_subset_is_nullable_only_through_optional_lists(self):
        grammar = load_grammar("grammars/c_subset.bnf")
        nullable = compute_nullable(grammar)
        self.assertIn("StmtList", nullable)
        self.assertIn("ElseOpt", nullable)
        self.assertNotIn("Stmt", nullable)
        self.assertNotIn("Expr", nullable)


if __name__ == "__main__":
    unittest.main()
