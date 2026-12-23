from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr

from compiler.errors import SyntaxErrorGroup
from compiler.lexer.scanner import Lexer
from compiler.parser.parser import Parser


def parse(source):
    with redirect_stderr(io.StringIO()):
        tokens = Lexer(source).scan_tokens()
    return Parser(tokens).parse_program()


class SyntaxErrorRecoveryTests(unittest.TestCase):
    def test_recovery_collects_multiple_errors_and_keeps_positions(self):
        source = """class Student {
    public static void main() {
        int age = 20
        if (age >= 18) {
            age = age + 1
        }
    }
}
"""
        with self.assertRaises(SyntaxErrorGroup) as caught:
            parse(source)
        messages = [str(error) for error in caught.exception.errors]
        self.assertEqual(len(messages), 2)
        self.assertEqual(
            messages[0],
            "Syntax Error: Expected ';' but found 'if' at line 4, column 9",
        )
        self.assertEqual(
            messages[1],
            "Syntax Error: Expected ';' but found '}' at line 6, column 9",
        )


if __name__ == "__main__":
    unittest.main()
