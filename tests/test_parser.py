import unittest
from pathlib import Path

from src.ast_builder import build_ast
from src.grammar_model import load_grammar
from src.lexer import LexError, tokenize
from src.lalr import build_lalr_table
from src.lr1 import build_lr1_table
from src.parser import ParseError, parse
from src.slr import build_slr_table

ROOT = Path(__file__).resolve().parents[1]


def table_for(algorithm="slr"):
    grammar = load_grammar(ROOT / "grammars" / "c_subset.bnf")
    if algorithm == "slr":
        return build_slr_table(grammar)
    if algorithm == "lalr":
        return build_lalr_table(grammar)
    return build_lr1_table(grammar)


def parse_text(source, algorithm="slr", trace=False):
    return parse(tokenize(source, "<test>"), table_for(algorithm), collect_trace=trace)


class ParserTests(unittest.TestCase):
    def test_basic_program_parses_with_all_three_tables(self):
        source = (ROOT / "examples" / "basic.c").read_text(encoding="utf-8")
        for algorithm in ("slr", "lalr", "lr1"):
            with self.subTest(algorithm=algorithm):
                result = parse_text(source, algorithm)
                self.assertEqual(result.root.symbol, "Program")

    def test_multiplication_binds_tighter_than_addition(self):
        result = parse_text("int x; x = 2 + 3 * 4;")
        ast = build_ast(result.root)
        assign = ast.children[1]
        self.assertEqual(assign.kind, "Assign")
        expression = assign.children[0]
        self.assertEqual((expression.kind, expression.value), ("BinOp", "+"))
        self.assertEqual((expression.children[1].kind, expression.children[1].value), ("BinOp", "*"))

    def test_parentheses_override_precedence(self):
        result = parse_text("int x; x = (2 + 3) * 4;")
        ast = build_ast(result.root)
        expression = ast.children[1].children[0]
        self.assertEqual((expression.kind, expression.value), ("BinOp", "*"))
        self.assertEqual((expression.children[0].kind, expression.children[0].value), ("BinOp", "+"))

    def test_comparison_is_lower_precedence_than_arithmetic(self):
        result = parse_text("int x; x = 1 + 2 < 4;")
        ast = build_ast(result.root)
        expression = ast.children[1].children[0]
        self.assertEqual((expression.kind, expression.value), ("BinOp", "<"))
        self.assertEqual((expression.children[0].kind, expression.children[0].value), ("BinOp", "+"))

    def test_if_else_ast(self):
        source = "int x; x = 1; if (x < 2) { print(x); } else { print(0); }"
        ast = build_ast(parse_text(source).root)
        if_node = ast.children[2]
        self.assertEqual(if_node.kind, "If")
        self.assertEqual(len(if_node.children), 3)
        self.assertEqual(if_node.children[1].kind, "Block")
        self.assertEqual(if_node.children[2].kind, "Block")

    def test_while_ast(self):
        source = "int n; n = 3; while (n > 0) { n = n - 1; }"
        ast = build_ast(parse_text(source).root)
        while_node = ast.children[2]
        self.assertEqual(while_node.kind, "While")
        self.assertEqual(while_node.children[0].value, ">")
        self.assertEqual(while_node.children[1].kind, "Block")

    def test_empty_program_is_accepted(self):
        result = parse_text("")
        self.assertEqual(result.root.symbol, "Program")
        self.assertEqual(result.root.children[0].symbol, "StmtList")
        self.assertEqual(result.root.children[0].children, [])
        self.assertEqual(build_ast(result.root).children, [])

    def test_missing_semicolon_reports_line_and_expected_token(self):
        with self.assertRaises(ParseError) as ctx:
            parse_text("int x\nx = 1;")
        error = ctx.exception
        self.assertEqual(error.token.line, 2)
        self.assertEqual(error.token.value, "x")
        self.assertIn(";", error.expected)

    def test_missing_operand_reports_expression_starters(self):
        with self.assertRaises(ParseError) as ctx:
            parse_text("int x; x = 1 + ;")
        self.assertIn("(", ctx.exception.expected)
        self.assertIn("id", ctx.exception.expected)
        self.assertIn("num", ctx.exception.expected)

    def test_unbalanced_brace_reports_end_of_file(self):
        with self.assertRaises(ParseError) as ctx:
            parse_text("if (1 < 2) { print(1);")
        self.assertEqual(ctx.exception.token.type, "$")
        self.assertIn("}", ctx.exception.expected)

    def test_lexical_error_is_raised_before_parsing(self):
        with self.assertRaises(LexError):
            parse_text("int x; x = 1 @ 2;")

    def test_trace_contains_shifts_and_ends_with_accept(self):
        result = parse_text("int x; x = 1;", trace=True)
        self.assertTrue(result.trace)
        self.assertTrue(any(step.action.startswith("s") for step in result.trace))
        self.assertTrue(any(step.action.startswith("r") for step in result.trace))
        self.assertEqual(result.trace[-1].action, "acc")

    def test_parse_tree_pretty_contains_terminals(self):
        result = parse_text("int x;")
        text = result.root.pretty()
        self.assertIn("Program", text)
        self.assertIn("Decl", text)
        self.assertIn("id (x)", text)


if __name__ == "__main__":
    unittest.main()
