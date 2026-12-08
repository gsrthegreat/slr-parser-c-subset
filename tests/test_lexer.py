import unittest

from src.lexer import LexError, tokenize


class LexerTests(unittest.TestCase):
    def test_keywords_identifiers_and_numbers(self):
        tokens = tokenize("int x; x = 123;")
        self.assertEqual(
            [(t.type, t.value) for t in tokens],
            [
                ("int", "int"),
                ("id", "x"),
                (";", ";"),
                ("id", "x"),
                ("=", "="),
                ("num", "123"),
                (";", ";"),
                ("$", ""),
            ],
        )

    def test_line_and_column_positions(self):
        tokens = tokenize("int x;\n  x = 1;")
        x_assignment = tokens[3]
        self.assertEqual((x_assignment.type, x_assignment.value), ("id", "x"))
        self.assertEqual((x_assignment.line, x_assignment.column), (2, 3))
        one = tokens[5]
        self.assertEqual((one.type, one.value), ("num", "1"))
        self.assertEqual((one.line, one.column), (2, 7))

    def test_comments_are_skipped(self):
        source = "// line comment\nint x; /* block\ncomment */ x = 1;"
        tokens = tokenize(source)
        self.assertEqual([t.type for t in tokens], ["int", "id", ";", "id", "=", "num", ";", "$"])

    def test_two_character_operators(self):
        tokens = tokenize("a == b != c <= d >= e")
        types = [t.type for t in tokens]
        self.assertIn("==", types)
        self.assertIn("!=", types)
        self.assertIn("<=", types)
        self.assertIn(">=", types)

    def test_unexpected_character_reports_position(self):
        with self.assertRaises(LexError) as ctx:
            tokenize("int x;\nx = 1 @ 2;")
        self.assertEqual(ctx.exception.line, 2)
        self.assertEqual(ctx.exception.column, 7)
        self.assertIn("unexpected character", str(ctx.exception))

    def test_unterminated_block_comment(self):
        with self.assertRaises(LexError) as ctx:
            tokenize("int x; /* never closed")
        self.assertIn("unterminated block comment", str(ctx.exception))

    def test_invalid_integer_literal(self):
        with self.assertRaises(LexError) as ctx:
            tokenize("int x; x = 12abc;")
        self.assertIn("invalid integer literal", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
