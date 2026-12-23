"""CLI checks that run with the current shared scanner and Member 5 modules."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CommentCliTests(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ROOT / "main.py"), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )

    def test_comment_only_input_succeeds(self) -> None:
        result = self.run_cli("--tokens", "tests/comments_only.mj")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Lexeme: , Token: EOF, line: 7, col: 1\n")
        self.assertEqual(result.stderr, "")

    def test_unclosed_comment_fails_with_separate_diagnostic(self) -> None:
        result = self.run_cli("--tokens", "tests/fixtures/errors/unclosed_comment.mj")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "Lexeme: , Token: EOF, line: 2, col: 1\n")
        self.assertEqual(
            result.stderr,
            "Error: unclosed comment starting at line 1, column 1.\n",
        )

    def test_panic_mode_reports_multiple_syntax_errors(self) -> None:
        result = self.run_cli("--parse", "inputs/invalid/multiple_syntax_errors.minijava")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(
            result.stderr,
            "Syntax Error: Expected ';' but found 'if' at line 4, column 9\n"
            "Syntax Error: Expected ';' but found '}' at line 6, column 9\n",
        )

    def test_full_pipeline_prints_single_annotated_tree(self) -> None:
        result = self.run_cli("inputs/valid/example.minijava")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Semantic Analysis Successful. Program is valid.", result.stdout)
        self.assertEqual(result.stdout.splitlines().count("Program"), 1)

    def test_missing_argument_shows_usage(self) -> None:
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertEqual(
            result.stderr,
            "Usage: python3 main.py [--tokens | --parse] <source-file>\n",
        )


if __name__ == "__main__":
    unittest.main()
