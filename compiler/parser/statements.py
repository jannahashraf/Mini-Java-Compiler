"""Statement and block grammar rules.

OWNER: Member 3 (Literals & Statements).

This mixin implements the statement half of the Phase 2 grammar:

    Block      -> LCUR StmtList RCUR
    StmtList   -> Statement StmtList | epsilon
    Statement  -> VarDecl SEMICOLON
                | AssignStmt SEMICOLON
                | ExprStmt SEMICOLON
                | ReturnStmt SEMICOLON
                | IfStmt | WhileStmt | ForStmt | Block
    IfStmt     -> IF LPAR Expression RPAR Statement (ELSE Statement)?
    WhileStmt  -> WHILE LPAR Expression RPAR Statement
    ForStmt    -> FOR LPAR ForInit SEMICOLON Expression SEMICOLON
                  ForUpdate RPAR Statement
    ReturnStmt -> RETURN | RETURN Expression
    VarDecl    -> Type IDENTIFIER (ASSIGN Expression)?
    AssignStmt -> Expression ASSIGN Expression
    ExprStmt   -> Expression
    ForInit    -> VarDecl | AssignStmt | epsilon
    ForUpdate  -> AssignStmt | ExprStmt | epsilon

Design notes
------------
* Every rule calls the other rules through ``self``. This module never imports
  another member's grammar module; expressions are delegated to
  ``ExpressionParserMixin.parse_expression`` (Member 4).
* ``if``/``else`` needs no special look-ahead: the inner ``parse_if_stmt`` is
  called first and consumes the ``else`` itself, so ``else`` binds to the
  nearest unmatched ``if`` (the classic dangling-else rule).
* An assignment is recognised *after* the left-hand expression has been
  parsed. The expression grammar stops before ``=`` because ``ASSIGN`` is not
  an expression operator, which also allows array/member targets such as
  ``items[0] = 1;``.
* Simple statements own their trailing semicolon (``Statement -> ...``
  ``SEMICOLON``); blocks and the three control statements do not.
"""
from __future__ import annotations

from compiler.ast.nodes import ParseTreeNode
from compiler.errors import MiniJavaSyntaxError
from compiler.tokens import TokenType

# Type tokens that can start a local variable declaration. Kept local so this
# section does not import compiler/parser/declarations.py (section boundary).
TYPE_TOKENS = {
    TokenType.INT,
    TokenType.FLOAT,
    TokenType.BOOLEAN,
    TokenType.BOOLEAN_TYPE,
    TokenType.CHAR,
    TokenType.STRING_TYPE,
}


class StatementParserMixin:
    # ------------------------------------------------------------------
    # Blocks
    # ------------------------------------------------------------------
    def parse_block(self):
        """Block -> LCUR StmtList RCUR"""
        node = ParseTreeNode("Block")
        node.add(ParseTreeNode("LCUR", self.expect(TokenType.LCUR, "{")))
        node.add(self.parse_stmt_list())
        node.add(ParseTreeNode("RCUR", self.expect(TokenType.RCUR, "}")))
        return node

    def parse_stmt_list(self):
        """StmtList -> Statement StmtList | epsilon"""
        node = ParseTreeNode("StmtList")
        while not self.check(TokenType.RCUR) and not self.is_at_end():
            start = self.position
            try:
                node.add(self.parse_statement())
            except MiniJavaSyntaxError as exc:
                self.record_error(exc)
                self.recover(start)
        return node

    # ------------------------------------------------------------------
    # Statement dispatcher
    # ------------------------------------------------------------------
    def parse_statement(self):
        """Statement -> Block | IfStmt | WhileStmt | ForStmt
                       | ReturnStmt SEMICOLON
                       | VarDecl SEMICOLON
                       | AssignStmt SEMICOLON
                       | ExprStmt SEMICOLON
        """
        node = ParseTreeNode("Statement")

        if self.check(TokenType.LCUR):
            node.add(self.parse_block())
            return node
        if self.check(TokenType.IF):
            node.add(self.parse_if_stmt())
            return node
        if self.check(TokenType.WHILE):
            node.add(self.parse_while_stmt())
            return node
        if self.check(TokenType.FOR):
            node.add(self.parse_for_stmt())
            return node
        if self.check(TokenType.RETURN):
            node.add(self.parse_return_stmt())
            node.add(self._expect_semicolon())
            return node
        if self.current.type in TYPE_TOKENS:
            node.add(self.parse_var_decl())
            node.add(self._expect_semicolon())
            return node

        # Everything else starts with an expression. Parse it once, then
        # decide whether it was an assignment target or a plain expression
        # statement. This keeps assignment targets like a[i] and obj.x valid
        # without duplicating the expression grammar.
        node.add(self._parse_assign_or_expr_stmt())
        node.add(self._expect_semicolon())
        return node

    # ------------------------------------------------------------------
    # Control-flow statements
    # ------------------------------------------------------------------
    def parse_if_stmt(self):
        """IfStmt -> IF LPAR Expression RPAR Statement (ELSE Statement)?

        The optionally consumed ``else`` is attached to *this* if, which is the
        innermost unmatched if because parse_statement() has already parsed any
        nested if that could have claimed it.
        """
        node = ParseTreeNode("IfStmt")
        node.add(ParseTreeNode("IF", self.expect(TokenType.IF, "if")))
        node.add(ParseTreeNode("LPAR", self.expect(TokenType.LPAR, "(")))
        node.add(self._parse_required_condition("if", TokenType.RPAR))
        node.add(ParseTreeNode("RPAR", self.expect(TokenType.RPAR, ")")))
        node.add(self.parse_statement())
        if self.match(TokenType.ELSE):
            node.add(ParseTreeNode("ELSE", self.previous))
            node.add(self.parse_statement())
        return node

    def parse_while_stmt(self):
        """WhileStmt -> WHILE LPAR Expression RPAR Statement"""
        node = ParseTreeNode("WhileStmt")
        node.add(ParseTreeNode("WHILE", self.expect(TokenType.WHILE, "while")))
        node.add(ParseTreeNode("LPAR", self.expect(TokenType.LPAR, "(")))
        node.add(self._parse_required_condition("while", TokenType.RPAR))
        node.add(ParseTreeNode("RPAR", self.expect(TokenType.RPAR, ")")))
        node.add(self.parse_statement())
        return node

    def parse_for_stmt(self):
        """ForStmt -> FOR LPAR ForInit SEMICOLON Expression SEMICOLON
                       ForUpdate RPAR Statement
        """
        node = ParseTreeNode("ForStmt")
        node.add(ParseTreeNode("FOR", self.expect(TokenType.FOR, "for")))
        node.add(ParseTreeNode("LPAR", self.expect(TokenType.LPAR, "(")))
        node.add(self.parse_for_init())
        node.add(self._expect_semicolon())
        node.add(self._parse_required_condition("for", TokenType.SEMICOLON))
        node.add(self._expect_semicolon())
        node.add(self.parse_for_update())
        node.add(ParseTreeNode("RPAR", self.expect(TokenType.RPAR, ")")))
        node.add(self.parse_statement())
        return node

    def parse_return_stmt(self):
        """ReturnStmt -> RETURN | RETURN Expression"""
        node = ParseTreeNode("ReturnStmt")
        node.add(ParseTreeNode("RETURN", self.expect(TokenType.RETURN, "return")))
        # A missing semicolon before '}' should be reported as the missing
        # semicolon by the caller, not as a missing expression here.
        if (
            not self.check(TokenType.SEMICOLON)
            and not self.check(TokenType.RCUR)
            and not self.is_at_end()
        ):
            node.add(self.parse_expression())
        return node

    # ------------------------------------------------------------------
    # Simple statements
    # ------------------------------------------------------------------
    def parse_var_decl(self):
        """VarDecl -> Type IDENTIFIER (ASSIGN Expression)?"""
        node = ParseTreeNode("VarDecl")
        node.add(self.parse_type())
        node.add(
            ParseTreeNode(
                "IDENTIFIER", self.expect(TokenType.IDENTIFIER, "variable name")
            )
        )
        if self.match(TokenType.ASSIGN):
            node.add(ParseTreeNode("ASSIGN", self.previous))
            node.add(self.parse_expression())
        return node

    def parse_assign_stmt(self):
        """AssignStmt -> Expression ASSIGN Expression

        The left-hand side is parsed as an expression; the expression grammar
        stops at ``=`` because ASSIGN is not an expression operator.
        """
        return self._parse_assign_tail(self.parse_expression())

    def parse_expr_stmt(self):
        """ExprStmt -> Expression"""
        node = ParseTreeNode("ExprStmt")
        node.add(self.parse_expression())
        return node

    # ------------------------------------------------------------------
    # For-loop helpers
    # ------------------------------------------------------------------
    def parse_for_init(self):
        """ForInit -> VarDecl | AssignStmt | epsilon"""
        node = ParseTreeNode("ForInit")
        if self.check(TokenType.SEMICOLON):
            return node  # empty initializer, e.g. for (; ...)
        if self.current.type in TYPE_TOKENS:
            node.add(self.parse_var_decl())
        else:
            node.add(self.parse_assign_stmt())
        return node

    def parse_for_update(self):
        """ForUpdate -> AssignStmt | ExprStmt | epsilon"""
        node = ParseTreeNode("ForUpdate")
        if self.check(TokenType.RPAR):
            return node  # empty update, e.g. for (...; ...; )
        node.add(self._parse_assign_or_expr_stmt())
        return node

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------
    def _parse_assign_or_expr_stmt(self):
        """Build AssignStmt if an ASSIGN follows the parsed expression."""
        target = self.parse_expression()
        if self.check(TokenType.ASSIGN):
            return self._parse_assign_tail(target)
        node = ParseTreeNode("ExprStmt")
        node.add(target)
        return node

    def _parse_assign_tail(self, target):
        """Finish AssignStmt after its target expression has been parsed."""
        node = ParseTreeNode("AssignStmt")
        node.add(target)
        node.add(ParseTreeNode("ASSIGN", self.expect(TokenType.ASSIGN, "=")))
        node.add(self.parse_expression())
        return node

    def _parse_required_condition(self, construct: str, terminator: TokenType):
        """Parse a condition and reject an empty one with a clear message."""
        if self.check(terminator):
            self.error(
                f"Expected condition expression in '{construct}' "
                f"but found '{self.current.lexeme}'"
            )
        return self.parse_expression()

    def _expect_semicolon(self):
        return ParseTreeNode(
            "SEMICOLON", self.expect(TokenType.SEMICOLON, ";")
        )
