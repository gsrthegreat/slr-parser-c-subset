"""Lexical analyser for the C subset accepted by the SLR(1) parser.

Token types are the grammar's terminal names: keywords and operators use
their own spelling, identifiers become ``id`` and integer literals become
``num``.  Every token records its one-based line and column so that parser
and lexer diagnostics can point at the source.
"""

from __future__ import annotations

from dataclasses import dataclass

EOF_TYPE = "$"
KEYWORDS = frozenset({"int", "if", "else", "while", "print"})
TWO_CHAR_OPERATORS = frozenset({"==", "!=", "<=", ">="})
SINGLE_CHAR_TOKENS = frozenset("+-*/=<>{}();,")


class LexError(Exception):
    """A lexical error with a source position."""

    def __init__(self, message: str, line: int, column: int):
        super().__init__(message)
        self.message = message
        self.line = line
        self.column = column

    def __str__(self) -> str:
        return f"lexical error at line {self.line}, column {self.column}: {self.message}"


@dataclass(frozen=True)
class Token:
    type: str
    value: str
    line: int
    column: int
    offset: int

    def display(self) -> str:
        if self.type == EOF_TYPE:
            return "end of file"
        if self.type == self.value:
            return repr(self.value)
        return f"{self.type} {self.value!r}"

    def to_dict(self) -> dict[str, object]:
        return {
            "type": self.type,
            "value": self.value,
            "line": self.line,
            "column": self.column,
            "offset": self.offset,
        }


class Lexer:
    def __init__(self, source: str, filename: str = "<source>"):
        self.source = source
        self.filename = filename
        self.length = len(source)
        self.pos = 0
        self.line = 1
        self.column = 1

    def _peek(self, offset: int = 0) -> str:
        index = self.pos + offset
        return self.source[index] if index < self.length else ""

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return ch

    def _skip_whitespace_and_comments(self) -> None:
        while self.pos < self.length:
            ch = self._peek()
            if ch in " \t\r\n\f\v":
                self._advance()
                continue
            if ch == "/" and self._peek(1) == "/":
                while self.pos < self.length and self._peek() != "\n":
                    self._advance()
                continue
            if ch == "/" and self._peek(1) == "*":
                start_line, start_column = self.line, self.column
                self._advance()
                self._advance()
                while self.pos < self.length:
                    if self._peek() == "*" and self._peek(1) == "/":
                        self._advance()
                        self._advance()
                        break
                    self._advance()
                else:
                    raise LexError(
                        "unterminated block comment", start_line, start_column
                    )
                continue
            return

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while True:
            self._skip_whitespace_and_comments()
            if self.pos >= self.length:
                tokens.append(
                    Token(EOF_TYPE, "", self.line, self.column, self.pos)
                )
                return tokens

            start_line, start_column, start_offset = (
                self.line,
                self.column,
                self.pos,
            )
            ch = self._peek()

            if ch.isalpha() or ch == "_":
                value = []
                while self.pos < self.length and (
                    self._peek().isalnum() or self._peek() == "_"
                ):
                    value.append(self._advance())
                word = "".join(value)
                token_type = word if word in KEYWORDS else "id"
                tokens.append(
                    Token(token_type, word, start_line, start_column, start_offset)
                )
                continue

            if ch.isdigit():
                value = []
                while self.pos < self.length and self._peek().isdigit():
                    value.append(self._advance())
                # Reject malformed literals such as 12abc early.
                if self.pos < self.length and (
                    self._peek().isalpha() or self._peek() == "_"
                ):
                    bad = []
                    while self.pos < self.length and (
                        self._peek().isalnum() or self._peek() == "_"
                    ):
                        bad.append(self._advance())
                    raise LexError(
                        f"invalid integer literal {''.join(value) + ''.join(bad)!r}",
                        start_line,
                        start_column,
                    )
                tokens.append(
                    Token(
                        "num",
                        "".join(value),
                        start_line,
                        start_column,
                        start_offset,
                    )
                )
                continue

            two = ch + self._peek(1)
            if two in TWO_CHAR_OPERATORS:
                self._advance()
                self._advance()
                tokens.append(
                    Token(two, two, start_line, start_column, start_offset)
                )
                continue

            if ch in SINGLE_CHAR_TOKENS:
                self._advance()
                tokens.append(
                    Token(ch, ch, start_line, start_column, start_offset)
                )
                continue

            raise LexError(f"unexpected character {ch!r}", start_line, start_column)


def tokenize(source: str, filename: str = "<source>") -> list[Token]:
    return Lexer(source, filename).tokenize()
