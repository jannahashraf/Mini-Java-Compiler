from compiler.errors import MiniJavaSyntaxError
from compiler.tokens import TokenType

SYNCHRONIZING_TYPES = {
    TokenType.SEMICOLON,
    TokenType.LCUR,
    TokenType.RCUR,
    TokenType.IF,
    TokenType.ELSE,
    TokenType.WHILE,
    TokenType.FOR,
    TokenType.RETURN,
    TokenType.CLASS,
    TokenType.PUBLIC,
    TokenType.PRIVATE,
    TokenType.PROTECTED,
    TokenType.STATIC,
    TokenType.VOID,
    TokenType.INT,
    TokenType.FLOAT,
    TokenType.CHAR,
    TokenType.BOOLEAN_TYPE,
    TokenType.STRING_TYPE,
    TokenType.IDENTIFIER,
    TokenType.EOF,
}


class ParserBase:
    def __init__(self, tokens):
        self.tokens = list(tokens)
        self.position = 0
        self.errors = []

    @property
    def current(self):
        return self.tokens[self.position]

    @property
    def previous(self):
        return self.tokens[max(0, self.position - 1)]

    def is_at_end(self):
        return self.current.type is TokenType.EOF

    def check(self, token_type):
        return self.current.type is token_type

    def advance(self):
        token = self.current
        if not self.is_at_end():
            self.position += 1
        return token

    def match(self, *token_types):
        if self.current.type in token_types:
            return self.advance()
        return None

    def expect(self, token_type, description=None):
        if self.check(token_type):
            return self.advance()
        expected = description or token_type.value
        self.error(f"Expected '{expected}'")

    def error(self, message):
        if message.lower().startswith("expected "):
            if self.is_at_end():
                message = message.removesuffix(" but found ''")
            if " but found " not in message:
                found = "end of input" if self.is_at_end() else repr(self.current.lexeme)
                message = f"{message} but found {found}"
        raise MiniJavaSyntaxError(message, self.current.line, self.current.column)

    def record_error(self, exc):
        # A single truncated input can also leave multiple enclosing blocks open.
        if self.is_at_end() and self.errors:
            last = self.errors[-1]
            if (last.line, last.column) == (exc.line, exc.column):
                return last
        self.errors.append(exc)
        return exc

    def recover(self, start_position=None, restart_tokens=SYNCHRONIZING_TYPES):
        self.synchronize(start_position, restart_tokens)

    def synchronize(self, start_position=None, restart_tokens=SYNCHRONIZING_TYPES):
        """Skip the failed item without consuming its sibling or enclosing brace."""
        brace_depth = 0
        while not self.is_at_end():
            if brace_depth == 0:
                if self.match(TokenType.SEMICOLON) or self.check(TokenType.RCUR):
                    return
                # A rule that rejected its first token must not retry that token.
                if self.position != start_position and self.current.type in restart_tokens:
                    return
            # Inside a discarded method body, a local variable isn't a new field.
            token = self.advance()
            if token.type is TokenType.LCUR:
                brace_depth += 1
            elif token.type is TokenType.RCUR:
                brace_depth -= 1
