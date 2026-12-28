from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr

from compiler.ast.printer import format_tree
from compiler.lexer.scanner import Lexer
from compiler.parser.parser import Parser
from compiler.semantic.analyzer import SemanticAnalyzer, SemanticErrorGroup
from compiler.semantic.symbol_table import SymbolEntry


def build_tree(source):
    with redirect_stderr(io.StringIO()):
        tokens = Lexer(source).scan_tokens()
    return Parser(tokens).parse_program()


def analyze(source):
    tree = build_tree(source)
    analyzer = SemanticAnalyzer(print_results=False)
    return analyzer, tree, analyzer.analyze(tree)


def find_entry(analyzer, name, kind=None):
    for scope in analyzer.symbols.all_scopes:
        for entry in scope.entries():
            if entry.name == name and (kind is None or entry.kind == kind):
                return entry
    return None


class SemanticAnalyzerTests(unittest.TestCase):
    def test_valid_program_declares_scoped_entries(self):
        source = """
class Student {
    public static void main() {
        int age = 20;
        float grade = 85;
        {
            String name = "Ali";
        }
    }
}
"""
        analyzer, tree, result = analyze(source)
        self.assertTrue(result)
        self.assertTrue(analyzer.symbols.lookup("Student", kind="class"))
        main_entries = [
            entry
            for scope in analyzer.symbols.all_scopes
            for entry in scope.entries()
            if entry.name == "main" and entry.kind == "method"
        ]
        self.assertEqual(len(main_entries), 1)
        self.assertEqual(find_entry(analyzer, "age").data_type, "int")
        self.assertEqual(find_entry(analyzer, "grade").data_type, "float")
        self.assertEqual(len(analyzer.symbols.all_scopes), 4)
        dump = analyzer.symbols.dump()
        self.assertIn("Scope: global.Student (class)", dump)
        self.assertIn("Scope: global.Student.main (method)", dump)
        self.assertIn("variable", dump)
        tree_text = format_tree(tree)
        self.assertIn("type=int", tree_text)
        self.assertIn("symbol=age:variable", tree_text)

    def test_multiple_errors_are_reported_without_crashing(self):
        source = """
class Student {
    public static void main() {
        int age = "Ali";
        if (age) { }
        total = 5;
    }
}
"""
        with self.assertRaises(SemanticErrorGroup) as caught:
            analyze(source)
        messages = [str(error) for error in caught.exception.errors]
        self.assertEqual(len(messages), 3)
        self.assertTrue(any("Type mismatch" in message for message in messages))
        self.assertTrue(any("If condition must be boolean" in message for message in messages))
        self.assertTrue(any("Undeclared variable 'total'" in message for message in messages))
        self.assertTrue(all("line" in message and "column" in message for message in messages))

    def test_redeclaration_and_block_scope_are_enforced(self):
        source = """
class Student {
    public static void main() {
        int x = 1;
        int x = 2;
        {
            int y = 3;
        }
        y = 4;
    }
}
"""
        with self.assertRaises(SemanticErrorGroup) as caught:
            analyze(source)
        messages = [str(error) for error in caught.exception.errors]
        self.assertTrue(any("already declared in this scope" in message for message in messages))
        self.assertTrue(any("Undeclared variable 'y'" in message for message in messages))

    def test_method_call_checks_argument_types(self):
        source = """
class Student {
    public static void main() {
        int result = add(1, "x");
    }
    public static int add(int a, int b) {
        return a + b;
    }
}
"""
        with self.assertRaises(SemanticErrorGroup) as caught:
            analyze(source)
        self.assertTrue(
            any(
                "expects (int, int)" in str(error)
                for error in caught.exception.errors
            )
        )

    def test_array_index_must_be_int(self):
        source = """
class Student {
    public static void main() {
        int[] values;
        values[1.5] = 2;
    }
}
"""
        with self.assertRaises(SemanticErrorGroup) as caught:
            analyze(source)
        self.assertTrue(
            any("Array index must be int" in str(error) for error in caught.exception.errors)
        )

    def test_string_concatenation_and_definite_return_paths(self):
        source = """
class Student {
    public static void main() {
        String message = "Hello " + "world";
        if (true) {
            int unreachable = 1;
        }
    }
    public static int always() {
        if (true) {
            return 1;
        }
    }
}
"""
        analyzer, _, result = analyze(source)
        self.assertTrue(result)
        self.assertEqual(find_entry(analyzer, "message").data_type, "String")

    def test_missing_return_without_else_is_reported(self):
        source = """
class Student {
    public static void main() {
        int value = choose(true);
    }
    public static int choose(boolean flag) {
        if (flag) {
            return 1;
        }
    }
}
"""
        with self.assertRaises(SemanticErrorGroup) as caught:
            analyze(source)
        self.assertTrue(
            any(
                "must return a value on all paths" in str(error)
                for error in caught.exception.errors
            )
        )

    def test_symbol_entry_has_required_fields(self):
        entry = SymbolEntry(
            name="age",
            kind="variable",
            data_type="int",
            scope="global.Student.main",
            line=3,
            column=13,
        )
        self.assertEqual(entry.name, "age")
        self.assertEqual(entry.kind, "variable")
        self.assertEqual(entry.data_type, "int")
        self.assertEqual(entry.scope, "global.Student.main")
        self.assertEqual((entry.line, entry.column, entry.col), (3, 13, 13))


if __name__ == "__main__":
    unittest.main()
