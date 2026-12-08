"""Command-line interface for the SLR(1)/LALR(1)/LR(1) parser project."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .ast_builder import build_ast
from .grammar_model import GrammarError, load_grammar
from .lalr import build_lalr_table
from .lexer import LexError, tokenize
from .lr1 import build_lr1_table
from .parser import ParseError, ParseResult, parse
from .slr import build_slr_table

DEFAULT_GRAMMAR = "grammars/c_subset.bnf"


def _configure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def build_table(grammar, algorithm: str):
    if algorithm == "slr":
        return build_slr_table(grammar)
    if algorithm == "lalr":
        return build_lalr_table(grammar)
    if algorithm == "lr1":
        return build_lr1_table(grammar)
    raise ValueError(f"unknown algorithm {algorithm!r}")


def _read_source(args: argparse.Namespace) -> tuple[str, str]:
    if args.text is not None:
        return args.text, "<command-line>"
    if args.source == "-":
        return sys.stdin.read(), "<stdin>"
    path = Path(args.source)
    return path.read_text(encoding="utf-8"), str(path)


def _print_stats(table) -> None:
    stats = table.stats()
    print("Table statistics")
    print("----------------")
    for key in (
        "algorithm",
        "states",
        "productions",
        "terminals",
        "nonterminals",
        "action_entries",
        "goto_entries",
        "conflicts",
        "distinct_lr0_cores",
    ):
        if key in stats:
            print(f"{key:20s}: {stats[key]}")
    if table.conflicts:
        print("Conflicts")
        for conflict in table.conflicts:
            print(f"  - {conflict}")
    else:
        print("Conflicts           : none")


def _print_trace(result: ParseResult, limit: int) -> None:
    print("Parse trace")
    print("-----------")
    print(f"{'Step':>4}  {'State stack':<24} {'Symbol stack':<30} {'Lookahead':<18} Action")
    steps = result.trace
    if len(steps) > limit:
        shown = steps[: limit // 2] + steps[-(limit - limit // 2) :]
        omitted = len(steps) - len(shown)
    else:
        shown = steps
        omitted = 0
    for index, step in enumerate(shown):
        if omitted and index == limit // 2:
            print(f"... {omitted} steps omitted ...")
        states = " ".join(str(s) for s in step.states)
        symbols = " ".join(step.symbols)
        if len(states) > 24:
            states = "..." + states[-21:]
        if len(symbols) > 30:
            symbols = "..." + symbols[-27:]
        print(
            f"{step.step:>4}  {states:<24} {symbols:<30} {step.lookahead:<18} {step.action}"
        )


def _result_payload(
    result: ParseResult,
    table,
    source: str,
    filename: str,
    include_ast: bool,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": "success",
        "filename": filename,
        "source": source,
        "table": table.stats(),
        "tokens": [token.to_dict() for token in result.tokens],
        "tree": result.root.to_dict(),
        "trace": [step.to_dict() for step in result.trace],
    }
    if include_ast:
        payload["ast"] = build_ast(result.root).to_dict()
    return payload


def command_parse(args: argparse.Namespace) -> int:
    grammar = load_grammar(args.grammar)
    table = build_table(grammar, args.algorithm)
    source, filename = _read_source(args)
    tokens = tokenize(source, filename)

    try:
        result = parse(tokens, table, collect_trace=args.trace)
    except ParseError as exc:
        if args.json:
            payload = {
                "status": "error",
                "filename": filename,
                "source": source,
                "table": table.stats(),
                "message": str(exc),
                "token": exc.token.to_dict(),
                "expected": exc.expected,
                "state": exc.state,
            }
            Path(args.json).write_text(
                json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        raise

    if not args.quiet:
        print(f"Grammar     : {args.grammar}")
        print(f"Algorithm   : {getattr(table, 'algorithm', args.algorithm.upper())}")
        print(f"Input       : {filename}")
        print(f"Tokens      : {len(tokens) - 1}")
        print("Result      : PARSE SUCCESSFUL")
        if args.stats:
            print()
            _print_stats(table)
        if args.dump_table:
            print()
            print("ACTION/GOTO table")
            print("-----------------")
            print(table.dump_table())
        if args.trace:
            print()
            _print_trace(result, args.trace_limit)
        if args.tree:
            print()
            print("Parse tree")
            print("----------")
            print(result.root.pretty())
        if args.ast:
            print()
            print("Abstract syntax tree")
            print("---------------------")
            print(build_ast(result.root).pretty())

    if args.json:
        payload = _result_payload(result, table, source, filename, args.ast)
        Path(args.json).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        if not args.quiet:
            print(f"\nJSON written to {args.json}")
    return 0


def command_table(args: argparse.Namespace) -> int:
    grammar = load_grammar(args.grammar)
    table = build_table(grammar, args.algorithm)
    _print_stats(table)
    if args.dump:
        print()
        print(table.dump_table())
    if args.json:
        payload = {
            "grammar": grammar.summary(),
            "table": table.stats(),
            "action": {
                str(state): {symbol: str(action) for symbol, action in row.items()}
                for state, row in sorted(table.action.items())
            },
            "goto": {
                str(state): dict(row) for state, row in sorted(table.goto.items())
            },
        }
        Path(args.json).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"\nJSON written to {args.json}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Table-driven SLR(1)/LALR(1)/LR(1) parser for a C subset"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    parse_parser = subparsers.add_parser("parse", help="lex and parse a source file")
    parse_parser.add_argument("--grammar", default=DEFAULT_GRAMMAR)
    source_group = parse_parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--source", help="source file, or - for stdin")
    source_group.add_argument("--text", help="source text supplied on the command line")
    parse_parser.add_argument(
        "--algorithm", choices=["slr", "lalr", "lr1"], default="slr"
    )
    parse_parser.add_argument("--tree", action="store_true", help="print parse tree")
    parse_parser.add_argument("--ast", action="store_true", help="print AST")
    parse_parser.add_argument("--trace", action="store_true", help="print parse trace")
    parse_parser.add_argument(
        "--trace-limit", type=int, default=40, help="maximum trace rows to print"
    )
    parse_parser.add_argument("--stats", action="store_true", help="print table statistics")
    parse_parser.add_argument(
        "--dump-table", action="store_true", help="print the ACTION/GOTO table"
    )
    parse_parser.add_argument("--json", help="write full result as JSON")
    parse_parser.add_argument("--quiet", action="store_true", help="suppress text output")
    parse_parser.set_defaults(func=command_parse)

    table_parser = subparsers.add_parser("table", help="build and inspect a parsing table")
    table_parser.add_argument("--grammar", default=DEFAULT_GRAMMAR)
    table_parser.add_argument(
        "--algorithm", choices=["slr", "lalr", "lr1"], default="slr"
    )
    table_parser.add_argument("--dump", action="store_true", help="print full table")
    table_parser.add_argument("--json", help="write table and statistics as JSON")
    table_parser.set_defaults(func=command_table)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (GrammarError, LexError, ParseError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
