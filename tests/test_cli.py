import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-m", "src.cli", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


class CLITests(unittest.TestCase):
    def test_parse_success(self):
        process = run_cli(
            "parse",
            "--grammar",
            "grammars/c_subset.bnf",
            "--source",
            "examples/basic.c",
            "--tree",
            "--ast",
            "--stats",
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("PARSE SUCCESSFUL", process.stdout)
        self.assertIn("Parse tree", process.stdout)
        self.assertIn("Abstract syntax tree", process.stdout)
        self.assertIn("states", process.stdout)

    def test_parse_error_exit_code_and_message(self):
        process = run_cli(
            "parse",
            "--source",
            "examples/error_missing_semicolon.c",
        )
        self.assertEqual(process.returncode, 1)
        self.assertIn("syntax error", process.stderr)
        self.assertIn("line 2", process.stderr)

    def test_lexical_error_exit_code_and_message(self):
        process = run_cli("parse", "--source", "examples/error_lexical.c")
        self.assertEqual(process.returncode, 1)
        self.assertIn("lexical error", process.stderr)

    def test_table_command_reports_lr1_states(self):
        process = run_cli("table", "--algorithm", "lr1")
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("LR(1)", process.stdout)
        self.assertIn("128", process.stdout)

    def test_json_output_contains_tree_and_ast(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "result.json"
            process = run_cli(
                "parse",
                "--source",
                "examples/basic.c",
                "--ast",
                "--json",
                str(target),
            )
            self.assertEqual(process.returncode, 0, process.stderr)
            payload = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "success")
            self.assertEqual(payload["tree"]["symbol"], "Program")
            self.assertEqual(payload["ast"]["kind"], "Program")
            self.assertEqual(payload["table"]["conflicts"], 0)

    def test_lalr_parses_same_program(self):
        process = run_cli(
            "parse",
            "--source",
            "examples/control.c",
            "--algorithm",
            "lalr",
            "--quiet",
        )
        self.assertEqual(process.returncode, 0, process.stderr)


if __name__ == "__main__":
    unittest.main()
