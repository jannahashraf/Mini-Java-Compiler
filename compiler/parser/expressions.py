from compiler.ast.nodes import ParseTreeNode
from compiler.tokens import TokenType


class ExpressionParserMixin:
    def parse_expression(self):
        return self.parse_or_expression()

    def parse_or_expression(self):
        return self.parse_and_expression()

    def parse_and_expression(self):
        return self.parse_equality()

    def parse_equality(self):
        left = self.parse_relational()
        while self.check(TokenType.LOGOP) and self.current.lexeme in ("==", "!="):
            op = self.advance()
            right = self.parse_relational()
            node = ParseTreeNode("Equality", op)
            node.add(left)
            node.add(right)
            left = node
        return left

    def parse_relational(self):
        left = self.parse_additive()
        while self.check(TokenType.LOGOP) and self.current.lexeme in (
            ">",
            "<",
            ">=",
            "<=",
        ):
            op = self.advance()
            right = self.parse_additive()
            node = ParseTreeNode("Relational", op)
            node.add(left)
            node.add(right)
            left = node
        return left

    def parse_additive(self):
        left = self.parse_multiplicative()
        while self.check(TokenType.MATHOP) and self.current.lexeme in ("+", "-"):
            op = self.advance()
            right = self.parse_multiplicative()
            node = ParseTreeNode("Additive", op)
            node.add(left)
            node.add(right)
            left = node
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while self.check(TokenType.MATHOP) and self.current.lexeme in (
            "*",
            "/",
            "%",
        ):
            op = self.advance()
            right = self.parse_unary()
            node = ParseTreeNode("Multiplicative", op)
            node.add(left)
            node.add(right)
            left = node
        return left

    def parse_unary(self):
        if self.check(TokenType.LOGOP) and self.current.lexeme == "!":
            op = self.advance()
            operand = self.parse_unary()
            node = ParseTreeNode("Unary", op)
            node.add(operand)
            return node
        if self.check(TokenType.MATHOP) and self.current.lexeme == "-":
            op = self.advance()
            operand = self.parse_unary()
            node = ParseTreeNode("Unary", op)
            node.add(operand)
            return node
        return self.parse_postfix()

    def parse_postfix(self):
        node = self.parse_primary()
        while True:
            if self.check(TokenType.LSQU):
                self.advance()
                index = self.parse_expression()
                self.expect(TokenType.RSQU)
                wrapper = ParseTreeNode("IndexAccess")
                wrapper.add(node)
                wrapper.add(index)
                node = wrapper
            elif self.check(TokenType.DOT):
                self.advance()
                member = self.expect(TokenType.IDENTIFIER)
                wrapper = ParseTreeNode("MemberAccess")
                wrapper.add(node)
                wrapper.add(ParseTreeNode("Identifier", member))
                node = wrapper
            elif self.check(TokenType.LPAR):
                self.advance()
                args = self.parse_arg_list()
                self.expect(TokenType.RPAR)
                wrapper = ParseTreeNode("Call")
                wrapper.add(node)
                wrapper.add(args)
                node = wrapper
            else:
                break
        return node

    def parse_primary(self):
        if self.match(TokenType.IDENTIFIER):
            return ParseTreeNode("Identifier", self.previous)
        if self.match(TokenType.NUMBER):
            return ParseTreeNode("Number", self.previous)
        if self.match(TokenType.STRING):
            return ParseTreeNode("String", self.previous)
        if self.match(TokenType.BOOLEAN_LITERAL):
            return ParseTreeNode("BooleanLiteral", self.previous)
        if self.match(TokenType.LPAR):
            expr = self.parse_expression()
            self.expect(TokenType.RPAR)
            return expr
        self.error("expected expression")

    def parse_arg_list(self):
        node = ParseTreeNode("ArgList")
        if not self.check(TokenType.RPAR):
            node.add(self.parse_expression())
            while self.match(TokenType.COMMA):
                node.add(self.parse_expression())
        return node
