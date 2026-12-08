# SLR(1) Parser for a C Subset

A compact, dependency-free Python implementation of a table-driven **SLR(1)** parser, with **LALR(1)** and **canonical LR(1)** table construction for comparison.

This is the runnable companion project for the Compiler Design Literature Review & Coding report. It demonstrates the complete front-end parsing pipeline on a small imperative C subset:

- lexer with line/column diagnostics
- BNF grammar loader with automatic `$accept -> start` augmentation
- nullable, FIRST and FOLLOW analysis
- LR(0) item sets, closure and GOTO
- SLR(1) ACTION/GOTO tables with explicit conflict reporting
- canonical LR(1) tables
- LALR(1) tables by merging LR(0) cores
- shared shift/reduce parser, parse tree, AST and trace
- command-line interface and 40 tests

## Requirements

- Python 3.11 or later
- No third-party packages

## Quick start

```bash
git clone https://github.com/gsrthegreat/slr-parser-c-subset.git
cd slr-parser-c-subset

python --version
python -m unittest discover -s tests
python -m src.cli parse --source examples/basic.c --ast --stats
```

The test suite should print:

```text
Ran 40 tests in ...s
OK
```

## Demo 1: parse a valid program

```bash
python -m src.cli parse --source examples/basic.c --tree --ast --stats
```

This parses declarations, arithmetic with precedence, `print`, and an `if/else`. The output includes:

- `Result: PARSE SUCCESSFUL`
- 55 tokens
- a 67-state SLR(1) table with 384 ACTION entries, 72 GOTO entries and 0 conflicts
- the concrete parse tree and a compact AST

`int x; x = 2 + 3 * 4; print(x);` produces `2 + (3 * 4)` in the AST, demonstrating precedence.

## Demo 2: show syntax and lexical errors

```bash
python -m src.cli parse --source examples/error_missing_semicolon.c
python -m src.cli parse --source examples/error_missing_operand.c
python -m src.cli parse --source examples/error_unbalanced.c
python -m src.cli parse --source examples/error_lexical.c
```

The parser reports the exact line, column, token, automaton state and expected terminal set. For example:

```text
syntax error at line 2, column 1 (state 21): no ACTION entry for this token near 'x'; expected one of: ;
```

## Demo 3: compare SLR(1), LALR(1) and canonical LR(1)

**Grammar G1** is the classic SLR-versus-LR(1) example:

```bash
python -m src.cli table --grammar grammars/assignment_expr.bnf --algorithm slr
python -m src.cli table --grammar grammars/assignment_expr.bnf --algorithm lalr
python -m src.cli table --grammar grammars/assignment_expr.bnf --algorithm lr1
```

Expected: SLR has one shift/reduce conflict in state 2 on `=`; LALR and canonical LR(1) have none.

**Grammar G2** is the standard LR(1)-but-not-LALR(1) example:

```bash
python -m src.cli table --grammar grammars/lr1_not_lalr.bnf --algorithm lalr
python -m src.cli table --grammar grammars/lr1_not_lalr.bnf --algorithm lr1
```

Expected: LALR has two reduce/reduce conflicts on `d` and `e`; canonical LR(1) has none.

## Demo 4: inspect a parse trace

```bash
python -m src.cli parse --source examples/control.c --algorithm slr --trace --trace-limit 20
```

The trace shows the state stack, symbol stack, lookahead and each shift/reduce/accept action.

## Supported language

```text
Program    : StmtList
StmtList   : StmtList Stmt | %empty
Stmt       : Decl ; | Assign ; | IfStmt | WhileStmt | PrintStmt ; | Block
Decl       : int id
Assign     : id = Expr
IfStmt     : if ( Expr ) Block ElseOpt
ElseOpt    : else Block | %empty
WhileStmt  : while ( Expr ) Block
PrintStmt  : print ( Expr )
Block      : { StmtList }
Expr       : Expr == Rel | Expr != Rel | Rel
Rel        : Rel < Add | Rel > Add | Rel <= Add | Rel >= Add | Add
Add        : Add + Term | Add - Term | Term
Term       : Term * Factor | Term / Factor | Factor
Factor     : ( Expr ) | id | num
```

Braces are mandatory around `if`/`while` bodies, which removes the dangling-else ambiguity. The parser stops at the first error and does not perform semantic analysis, error recovery or code generation.

## Project structure

```text
src/
  lexer.py          tokenisation and lexical diagnostics
  grammar_model.py  productions, BNF loader, augmentation
  analysis.py       nullable, FIRST, FOLLOW
  slr.py            LR(0), SLR(1), conflict records
  lr1.py            canonical LR(1)
  lalr.py           LALR(1) core merging
  parser.py         shared table-driven parser, parse tree, trace
  ast_builder.py    parse tree -> AST
  cli.py            parse/table commands
grammars/           C subset and comparison grammars
examples/           valid and invalid source programs
tests/              40 unit and integration tests
```

## Repository

Public repository: [https://github.com/gsrthegreat/slr-parser-c-subset](https://github.com/gsrthegreat/slr-parser-c-subset)

## Author

Gaurav SR (1MS23CS067)
