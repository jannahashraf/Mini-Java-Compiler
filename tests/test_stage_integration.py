"""End-to-end checks for the boundaries between lexer, parser, and semantic analysis."""
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from compiler.errors import SyntaxErrorGroup
from compiler.lexer.scanner import Lexer
from compiler.parser.parser import Parser


ROOT = Path(__file__).resolve().parents[1]


def run_cli(path, *options):
    return subprocess.run(
        [sys.executable, str(ROOT / "main.py"), *options, str(path)],
        capture_output=True,
        text=True,
        timeout=5,
    )


class StageIntegrationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "program.minijava"

    def test_parser_never_returns_a_partial_program_after_recovery(self):
        tokens = Lexer("class Broken { int x = ; } class Complete {}").scan_tokens()
        with self.assertRaises(SyntaxErrorGroup) as caught:
            Parser(tokens).parse_program()
        self.assertEqual(len(caught.exception.errors), 1)
        self.assertIn("expected expression but found ';'", str(caught.exception))

    def test_recovery_reports_errors_across_statements_members_and_classes(self):
        self.source.write_text(
            "class First {\n"
            "int = 1;\n"
            "void f() {\n"
            "int n = 1\n"
            "float x = ;\n"
            "{ char y = ; }\n"
            "}\n"
            "}\n"
            "class Last { int = 2; }\n",
            encoding="utf-8",
        )
        for options in (("--parse",), ()):
            with self.subTest(options=options):
                result = run_cli(self.source, *options)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr.splitlines(), [
                    "Syntax Error: Expected 'field name' but found '=' at line 2, column 5",
                    "Syntax Error: Expected ';' but found 'float' at line 5, column 1",
                    "Syntax Error: expected expression but found ';' at line 5, column 11",
                    "Syntax Error: expected expression but found ';' at line 6, column 12",
                    "Syntax Error: Expected 'field name' but found '=' at line 9, column 18",
                ])

    def test_recovery_resumes_at_next_class_and_stops_at_eof(self):
        self.source.write_text("stray\nclass B { void f() { if (true)", encoding="utf-8")
        result = run_cli(self.source, "--parse")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr.splitlines(), [
            "Syntax Error: Expected 'class' but found 'stray' at line 1, column 1",
            "Syntax Error: expected expression but found end of input at line 2, column 31",
        ])

    def test_bad_member_headers_do_not_hide_the_next_field(self):
        self.source.write_text(
            "class A {\n"
            "void bad;\n"
            "void f(int) { { int local; } }\n"
            "int x = ;\n"
            "}\n",
            encoding="utf-8",
        )
        result = run_cli(self.source)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr.splitlines(), [
            "Syntax Error: Expected type but found 'void' at line 2, column 1",
            "Syntax Error: Expected 'parameter name' but found ')' at line 3, column 11",
            "Syntax Error: expected expression but found ';' at line 4, column 9",
        ])

    def test_invalid_statement_starter_is_consumed_without_losing_next_statement(self):
        self.source.write_text(
            "class A { void f() {\n"
            "public int x = 1\n"
            "x = ;\n"
            "} }\n",
            encoding="utf-8",
        )
        result = run_cli(self.source, "--parse")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr.splitlines(), [
            "Syntax Error: expected expression but found 'public' at line 2, column 1",
            "Syntax Error: Expected ';' but found 'x' at line 3, column 1",
            "Syntax Error: expected expression but found ';' at line 3, column 5",
        ])

    def test_lexical_failure_stops_both_later_stages(self):
        source = ROOT / "tests/fixtures/errors/invalid_symbol.mj"
        for options in (("--parse",), ()):
            with self.subTest(options=options):
                result = run_cli(source, *options)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "Error: invalid character '@' at line 1, column 12.\n")

    def test_semantic_errors_are_only_reported_in_the_full_run(self):
        source = ROOT / "inputs/invalid/semantic_errors.minijava"
        parsed = run_cli(source, "--parse")
        self.assertEqual(parsed.returncode, 0, parsed.stderr)
        self.assertEqual(parsed.stderr, "")
        self.assertTrue(parsed.stdout.startswith("Syntax Analysis Successful.\nProgram\n"))
        self.assertNotIn("Semantic", parsed.stdout)

        analyzed = run_cli(source)
        self.assertEqual(analyzed.returncode, 1)
        self.assertEqual(analyzed.stdout, "")
        errors = analyzed.stderr.splitlines()
        self.assertEqual(len(errors), 4)
        locations = ("3, column 19", "4, column 13", "5, column 9", "7, column 13")
        for error, location in zip(errors, locations):
            self.assertTrue(error.startswith("Semantic Error:"), error)
            self.assertTrue(error.endswith(f"at line {location}"), error)

    def test_invalid_utf8_is_a_read_error(self):
        self.source.write_bytes(b"\xff")
        result = run_cli(self.source)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith(f"Error: cannot read '{self.source}':"))
        self.assertNotIn("Traceback", result.stderr)
