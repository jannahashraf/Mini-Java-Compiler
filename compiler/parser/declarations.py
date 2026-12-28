from compiler.ast.nodes import ParseTreeNode
from compiler.errors import MiniJavaSyntaxError, SyntaxErrorGroup
from compiler.tokens import TokenType


MODIFIER_TOKENS = {
    TokenType.PUBLIC,
    TokenType.PRIVATE,
    TokenType.PROTECTED,
    TokenType.STATIC,
}

TYPE_TOKENS = {
    TokenType.INT,
    TokenType.FLOAT,
    TokenType.BOOLEAN,
    TokenType.BOOLEAN_TYPE,
    TokenType.CHAR,
    TokenType.STRING_TYPE,
}

MEMBER_STARTS = MODIFIER_TOKENS | TYPE_TOKENS | {TokenType.VOID}


class DeclarationParserMixin:
    def parse_program(self):
        """Program -> ClassDecl | ClassDecl Program"""
        node = ParseTreeNode("Program")
        if not self.check(TokenType.CLASS):
            self.record_error(
                MiniJavaSyntaxError(
                    f"Expected 'class' but found '{self.current.lexeme}'",
                    self.current.line,
                    self.current.col,
                )
            )
            while not self.is_at_end() and not self.check(TokenType.CLASS):
                self.advance()
        while not self.is_at_end():
            if self.check(TokenType.CLASS):
                try:
                    node.add(self.parse_class_decl())
                except MiniJavaSyntaxError as exc:
                    self.record_error(exc)
                    self.recover()
                continue
            self.record_error(
                MiniJavaSyntaxError(
                    f"Unexpected token '{self.current.lexeme}' after class declaration",
                    self.current.line,
                    self.current.col,
                )
            )
            self.advance()
        if self.errors:
            raise SyntaxErrorGroup(self.errors)
        return node

    def parse_class_decl(self):
        """ClassDecl -> CLASS IDENTIFIER LCUR MemberList RCUR"""
        node = ParseTreeNode("ClassDecl")
        node.add(ParseTreeNode("CLASS", self.expect(TokenType.CLASS, "class")))
        node.add(ParseTreeNode("IDENTIFIER", self.expect(TokenType.IDENTIFIER, "class name")))
        node.add(ParseTreeNode("LCUR", self.expect(TokenType.LCUR, "{")))
        node.add(self.parse_member_list())
        node.add(ParseTreeNode("RCUR", self.expect(TokenType.RCUR, "}")))
        return node

    def parse_member_list(self):
        """MemberList -> Member MemberList | epsilon"""
        node = ParseTreeNode("MemberList")
        while not self.check(TokenType.RCUR) and not self.is_at_end():
            if not self._is_member_start():
                self.record_error(
                    MiniJavaSyntaxError(
                        f"Expected member declaration but found '{self.current.lexeme}'",
                        self.current.line,
                        self.current.col,
                    )
                )
                self.advance()
                continue
            start = self.position
            try:
                node.add(self.parse_member())
            except MiniJavaSyntaxError as exc:
                self.record_error(exc)
                self.recover(start, MEMBER_STARTS)
        return node

    def parse_member(self):
        """Member -> FieldDecl | MethodDecl

        Both forms start with modifiers followed by a type/return type and a name.
        Disambiguate by looking past modifiers and type: '(' means method, while
        ';' or '=' means field.
        """
        node = ParseTreeNode("Member")
        if self._looks_like_method():
            node.add(self.parse_method_decl())
        else:
            node.add(self.parse_field_decl())
        return node

    def parse_field_decl(self):
        """FieldDecl -> Modifiers Type IDENTIFIER SEMICOLON
                     | Modifiers Type IDENTIFIER ASSIGN Expression SEMICOLON"""
        node = ParseTreeNode("FieldDecl")
        node.add(self.parse_modifiers())
        node.add(self.parse_type())
        node.add(ParseTreeNode("IDENTIFIER", self.expect(TokenType.IDENTIFIER, "field name")))
        if self.match(TokenType.ASSIGN):
            node.add(ParseTreeNode("ASSIGN", self.previous))
            node.add(self.parse_expression())
        node.add(ParseTreeNode("SEMICOLON", self.expect(TokenType.SEMICOLON, ";")))
        return node

    def parse_method_decl(self):
        """MethodDecl -> Modifiers ReturnType MethodName LPAR ParamList RPAR Block"""
        node = ParseTreeNode("MethodDecl")
        node.add(self.parse_modifiers())
        node.add(self.parse_return_type())
        node.add(self.parse_method_name())
        node.add(ParseTreeNode("LPAR", self.expect(TokenType.LPAR, "(")))
        node.add(self.parse_param_list())
        node.add(ParseTreeNode("RPAR", self.expect(TokenType.RPAR, ")")))
        node.add(self.parse_block())
        return node

    def parse_method_name(self):
        """MethodName -> IDENTIFIER | MAIN"""
        node = ParseTreeNode("MethodName")
        token = self.match(TokenType.IDENTIFIER, TokenType.MAIN)
        if token is None:
            self.error(
                f"Expected method name but found '{self.current.lexeme}'"
            )
        node.add(ParseTreeNode(token.type.name, token))
        return node

    def parse_return_type(self):
        """ReturnType -> VOID | Type"""
        node = ParseTreeNode("ReturnType")
        if self.check(TokenType.VOID):
            node.add(ParseTreeNode("VOID", self.advance()))
            return node
        node.add(self.parse_type())
        return node

    def parse_modifiers(self):
        """Modifiers -> (PUBLIC | PRIVATE | PROTECTED | STATIC) Modifiers | epsilon"""
        node = ParseTreeNode("Modifiers")
        while self.current.type in MODIFIER_TOKENS:
            token = self.advance()
            node.add(ParseTreeNode(token.type.name, token))
        return node

    def parse_type(self):
        """Type -> INT | FLOAT | BOOLEAN | CHAR | STRING_TYPE (LSQU RSQU)?"""
        node = ParseTreeNode("Type")
        if self.current.type not in TYPE_TOKENS:
            self.error(f"Expected type but found '{self.current.lexeme}'")
        token = self.advance()
        node.add(ParseTreeNode(token.type.name, token))
        if self.match(TokenType.LSQU):
            node.add(ParseTreeNode("LSQU", self.previous))
            node.add(ParseTreeNode("RSQU", self.expect(TokenType.RSQU, "]")))
        return node

    def parse_param_list(self):
        """ParamList -> Param (COMMA Param)* | epsilon
        Param      -> Type IDENTIFIER"""
        node = ParseTreeNode("ParamList")
        if not self._is_type_start():
            return node
        node.add(self._parse_param())
        while self.match(TokenType.COMMA):
            node.add(ParseTreeNode("COMMA", self.previous))
            node.add(self._parse_param())
        return node

    def _parse_param(self):
        """Param -> Type IDENTIFIER"""
        node = ParseTreeNode("Param")
        node.add(self.parse_type())
        node.add(ParseTreeNode("IDENTIFIER", self.expect(TokenType.IDENTIFIER, "parameter name")))
        return node

    def _is_member_start(self):
        return self.current.type in MEMBER_STARTS

    def _is_type_start(self):
        return self.current.type in TYPE_TOKENS

    def _looks_like_method(self):
        """Look ahead past modifiers and type/return type to distinguish member kinds.

        A method is recognized when '(' follows the member name. A field is
        recognized when ';' or '=' follows the member name.
        """
        i = self.position
        while i < len(self.tokens) and self.tokens[i].type in MODIFIER_TOKENS:
            i += 1
        if i >= len(self.tokens):
            return False

        token_type = self.tokens[i].type
        if token_type is TokenType.VOID:
            i += 1
        elif token_type in TYPE_TOKENS:
            i += 1
            # Optional array suffix: [].
            if (
                i + 1 < len(self.tokens)
                and self.tokens[i].type is TokenType.LSQU
                and self.tokens[i + 1].type is TokenType.RSQU
            ):
                i += 2
        else:
            return False

        if i >= len(self.tokens):
            return False
        if self.tokens[i].type not in (TokenType.IDENTIFIER, TokenType.MAIN):
            return False
        i += 1
        if i >= len(self.tokens):
            return False
        return self.tokens[i].type is TokenType.LPAR
