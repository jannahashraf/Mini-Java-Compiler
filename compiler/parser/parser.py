from compiler.ast.nodes import ParseTreeNode
from compiler.errors import MiniJavaSyntaxError
from compiler.parser.base import SYNCHRONIZING_TYPES, ParserBase
from compiler.parser.declarations import MODIFIER_TOKENS, TYPE_TOKENS, DeclarationParserMixin
from compiler.parser.expressions import ExpressionParserMixin
from compiler.parser.statements import StatementParserMixin
from compiler.tokens import TokenType

MEMBER_STARTS = MODIFIER_TOKENS | TYPE_TOKENS | {TokenType.VOID, TokenType.CLASS}


class Parser(DeclarationParserMixin, StatementParserMixin, ExpressionParserMixin, ParserBase):
    def __init__(self, tokens):
        super().__init__(tokens)
        self._diagnostics: list[MiniJavaSyntaxError] | None = None

    def parse_with_diagnostics(self) -> tuple[ParseTreeNode | None, list[MiniJavaSyntaxError]]:
        """Recover across independent errors. Return (tree, []) or (None, errors)."""
        diagnostics = []
        self._diagnostics = diagnostics
        try:
            while True:
                try:
                    tree = self.parse_program()
                    return (None if diagnostics else tree), diagnostics
                except MiniJavaSyntaxError as error:
                    # The class structure was lost. Resume at the next class.
                    diagnostics.append(error)
                    while not self.is_at_end() and not self.check(TokenType.CLASS):
                        self.advance()
                    if self.is_at_end():
                        return None, diagnostics
        finally:
            self._diagnostics = None

    def parse_member(self):
        return self._parse_item(super().parse_member, MEMBER_STARTS)

    def parse_statement(self):
        return self._parse_item(super().parse_statement, SYNCHRONIZING_TYPES)

    def _parse_item(self, rule, restart_tokens):
        start = self.position
        try:
            return rule()
        except MiniJavaSyntaxError as error:
            if self._diagnostics is None or self.is_at_end():
                raise
            self._diagnostics.append(error)
            self.synchronize(start, restart_tokens)
            return ParseTreeNode("SyntaxError")
