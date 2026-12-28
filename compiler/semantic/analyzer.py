from compiler.ast.printer import format_tree
from compiler.errors import SemanticError, SemanticErrorGroup
from compiler.semantic.symbol_table import SymbolEntry, SymbolTable
from compiler.tokens import Token, TokenType

ERROR_TYPE = "error"
NUMERIC_TYPES = {"int", "float"}
BOOLEAN_TYPES = {"boolean"}
TYPE_TOKENS = {
    TokenType.INT: "int",
    TokenType.FLOAT: "float",
    TokenType.BOOLEAN: "boolean",
    TokenType.BOOLEAN_TYPE: "boolean",
    TokenType.CHAR: "char",
    TokenType.STRING_TYPE: "String",
    TokenType.VOID: "void",
}
COMPARISON_OPERATORS = {"<", ">", "<=", ">=", "==", "!="}
LOGICAL_OPERATORS = {"&&", "||", "!", "and", "or", "not"}
ARITHMETIC_OPERATORS = {"+", "-", "*", "/", "%"}
NAME_SYMBOLS = {
    "identifier", "id", "name", "classname", "fieldname", "variablename",
    "methodname", "paramname", "parameter", "param", "main",
}
NAME_TOKEN_TYPES = {TokenType.IDENTIFIER, TokenType.MAIN}
TYPE_SYMBOLS = {"type", "returntype", "returntype", "parametertype"}
SKIP_SYMBOLS = {
    "type", "returntype", "modifiers", "modifier", "expression", "expr",
    "args", "arglist", "block", "stmtlist", "statementlist", "paramlist",
    "params", "parameters",
}


class SemanticAnalyzer:
    def __init__(self, require_main=True, print_results=True):
        self.require_main = require_main
        self.print_results = print_results
        self.symbols = SymbolTable()
        self.errors = []
        self.current_class = None
        self.current_method = None

    def analyze(self, tree):
        self.symbols = SymbolTable()
        self.errors = []
        self.current_class = None
        self.current_method = None

        if tree is None:
            self._error("Missing parse tree", 0, 0)
        else:
            self._analyze_program(tree)

        if self.require_main and not self._has_main():
            self._error(
                "No entry point method 'public static void main' was declared",
                0,
                0,
            )

        if self.errors:
            raise SemanticErrorGroup(self.errors)

        if self.print_results:
            print("Semantic Analysis Successful. Program is valid.")
            self.symbols.print_dump()
            print(format_tree(tree))
        return True

    def _analyze_program(self, tree):
        if self._symbol(tree) in ("program", "root", "compilationunit"):
            children = tree.children
        else:
            children = [tree]

        for child in children:
            symbol = self._symbol(child)
            if symbol in ("classdecl", "class", "classdeclaration"):
                self._analyze_class(child)
            elif symbol in ("methoddecl", "method", "methoddeclaration"):
                self._analyze_method(child)
            elif symbol in ("fielddecl", "field", "fielddeclaration", "vardecl"):
                self._analyze_field(child)
            elif symbol in ("expression", "expr", "statement", "stmt"):
                self._analyze_statement(child)

    def _analyze_class(self, node):
        name, token = self._find_identifier(node)
        if not name:
            self._error("Class declaration has no name", *node.position())
            return
        line, column = self._position(token, node)

        entry = self._declare(
            name,
            kind="class",
            data_type=name,
            line=line,
            column=column,
        )
        node.annotate(symbol_entry=entry)
        self.symbols.enter_scope(name, "class")
        previous_class = self.current_class
        self.current_class = entry

        members = self._class_members(node)
        for member in members:
            self._analyze_class_member(member, declare_only=True)
        for member in members:
            self._analyze_class_member(member)

        self.current_class = previous_class
        self.symbols.exit_scope()

    def _class_members(self, node):
        members = []
        for child in node.children:
            symbol = self._symbol(child)
            if symbol in ("memberlist", "members", "member", "memberdecl"):
                members.extend(self._class_members(child))
            elif symbol in (
                "methoddecl", "method", "methoddeclaration",
                "fielddecl", "field", "fielddeclaration", "vardecl",
            ):
                members.append(child)
        return members

    def _analyze_class_member(self, node, declare_only=False):
        symbol = self._symbol(node)
        if symbol in ("methoddecl", "method", "methoddeclaration"):
            self._analyze_method(node, declare_only=declare_only)
        elif symbol in ("fielddecl", "field", "fielddeclaration", "vardecl"):
            self._analyze_field(node, declare_only=declare_only)

    def _analyze_field(self, node, kind="field", declare_only=False):
        data_type = self._type_of(node)
        name, token = self._find_identifier(node)
        if not name:
            self._error(f"{kind.capitalize()} declaration has no name", *node.position())
            return None
        line, column = self._position(token, node)
        entry = node.attributes.get("_declared_entry")
        if entry is None:
            entry = self._declare(
                name,
                kind=kind,
                data_type=data_type,
                line=line,
                column=column,
            )
            node.attributes["_declared_entry"] = entry
        node.annotate(data_type=data_type, symbol_entry=entry)
        if declare_only:
            return entry

        for child in node.children:
            if self._symbol(child) in (
                "expression", "expr", "initializer", "equality", "relational",
                "additive", "multiplicative", "unary", "postfix", "primary",
                "identifier", "number", "string", "booleanliteral", "call",
                "indexaccess", "memberaccess",
            ):
                actual = self._analyze_expression(child)
                self._check_compatible(data_type, actual, child, name)
        return entry

    def _analyze_method(self, node, declare_only=False):
        return_type = self._type_of(node)
        name, token = self._find_identifier(node)
        if not name:
            self._error("Method declaration has no name", *node.position())
            return None
        line, column = self._position(token, node)

        modifiers = self._modifiers(node)
        param_list = self._find_child(node, ("paramlist", "params", "parameters"))
        params = self._params(param_list) if param_list is not None else []
        param_types = [param[1] for param in params]
        signature = ",".join(param_types)

        entry = node.attributes.get("_declared_entry")
        if entry is None:
            entry = self._declare(
                name,
                kind="method",
                data_type=return_type,
                line=line,
                column=column,
                params=param_types,
                return_type=return_type,
                signature=signature,
                modifiers=modifiers,
            )
            node.attributes["_declared_entry"] = entry
        node.annotate(data_type=return_type, symbol_entry=entry)
        if declare_only:
            return entry

        self.symbols.enter_scope(name, "method")
        previous_method = self.current_method
        self.current_method = entry

        for param_name, param_type, param_token in params:
            param_line, param_column = self._position(param_token, node)
            try:
                self._declare(
                    param_name,
                    kind="parameter",
                    data_type=param_type,
                    line=param_line,
                    column=param_column,
                )
            except SemanticError as exc:
                self.errors.append(exc)

        body = self._find_child(node, ("block", "body", "stmtlist", "statementlist"))
        if body is not None:
            if self._symbol(body) == "block":
                self._analyze_block(body, reuse_scope=True)
            else:
                for statement in body.children:
                    self._analyze_statement(statement)
        else:
            for child in node.children:
                if self._symbol(child) not in NAME_SYMBOLS | TYPE_SYMBOLS | {
                    "modifiers", "modifier", "paramlist", "params", "parameters"
                }:
                    self._analyze_statement(child)

        if return_type not in (None, "void", "unknown", ERROR_TYPE):
            body_node = body if body is not None else node
            if not self._always_returns(body_node):
                self._error(
                    f"Method '{name}' must return a value on all paths",
                    line,
                    column,
                )

        self.current_method = previous_method
        self.symbols.exit_scope()
        return entry

    def _analyze_block(self, node, reuse_scope=False):
        if not reuse_scope:
            self.symbols.enter_scope(kind="block")
        for child in node.children:
            symbol = self._symbol(child)
            if symbol in ("lcure", "rcur", "lcur", "rcur"):
                continue
            if self._is_statement(child) or self._is_declaration(child):
                self._analyze_statement(child)
        if not reuse_scope:
            self.symbols.exit_scope()

    def _analyze_statement(self, node):
        symbol = self._symbol(node)
        if symbol in ("block", "body"):
            self._analyze_block(node)
        elif symbol in ("vardecl", "var declaration", "localdecl", "localdeclaration"):
            self._analyze_local_declaration(node)
        elif symbol in ("ifstmt", "if", "ifstatement"):
            self._analyze_if(node)
        elif symbol in ("whilestmt", "while", "whilestatement"):
            self._analyze_condition_statement(node, "while")
        elif symbol in ("forstmt", "for", "forstatement"):
            self._analyze_for(node)
        elif symbol in ("returnstmt", "return", "returnstatement"):
            self._analyze_return(node)
        elif symbol in ("assignstmt", "assignment", "assign"):
            self._analyze_assignment(node)
        elif symbol in ("elsebranch", "elsestmt", "elsestatement"):
            for child in node.children:
                self._analyze_statement(child)
        elif symbol in ("exprstmt", "expression", "expr", "statement", "stmt"):
            if symbol in ("statement", "stmt"):
                for child in node.children:
                    if self._is_statement(child) or self._is_declaration(child):
                        self._analyze_statement(child)
                    elif self._looks_like_expression(child):
                        self._analyze_expression(child)
            else:
                self._analyze_expression(node)
        elif symbol in ("stmtlist", "statementlist"):
            for child in node.children:
                self._analyze_statement(child)
        else:
            for child in node.children:
                if self._is_statement(child) or self._is_declaration(child):
                    self._analyze_statement(child)

    def _analyze_local_declaration(self, node):
        data_type = self._type_of(node)
        name, token = self._find_identifier(node)
        if not name:
            self._error("Variable declaration has no name", *node.position())
            return
        line, column = self._position(token, node)
        entry = self._declare(
            name,
            kind="variable",
            data_type=data_type,
            line=line,
            column=column,
        )
        node.annotate(data_type=data_type, symbol_entry=entry)

        for child in node.children:
            if self._symbol(child) in (
                "expression", "expr", "initializer", "equality", "relational",
                "additive", "multiplicative", "unary", "postfix", "primary",
                "identifier", "number", "string", "booleanliteral", "call",
                "indexaccess", "memberaccess",
            ):
                actual = self._analyze_expression(child)
                self._check_compatible(data_type, actual, child, name)

    def _analyze_if(self, node):
        condition = self._first_expression(node)
        if condition is not None:
            condition_type = self._analyze_expression(condition)
            self._check_boolean(condition_type, condition, "if")
        then_branch, else_branch = self._if_branches(node)
        if then_branch is not None:
            self._analyze_statement(then_branch)
        if else_branch is not None:
            self._analyze_statement(else_branch)

    def _analyze_condition_statement(self, node, context):
        condition = self._first_expression(node)
        if condition is not None:
            condition_type = self._analyze_expression(condition)
            self._check_boolean(condition_type, condition, context)
        for child in node.children:
            if child is condition:
                continue
            if self._is_statement(child):
                self._analyze_statement(child)

    def _analyze_for(self, node):
        self.symbols.enter_scope(kind="for")
        try:
            init = self._find_child(node, ("forinit", "init"))
            if init is not None:
                self._analyze_statement(init)
            condition = self._first_expression(node)
            if condition is not None:
                condition_type = self._analyze_expression(condition)
                self._check_boolean(condition_type, condition, "for")
            update = self._find_child(node, ("forupdate", "update"))
            if update is not None:
                self._analyze_statement(update)
            for child in node.children:
                if child in (init, condition, update):
                    continue
                if self._is_statement(child):
                    self._analyze_statement(child)
        finally:
            self.symbols.exit_scope()

    def _analyze_return(self, node):
        expression = self._first_expression(node)
        returned = self._analyze_expression(expression) if expression is not None else None
        expected = self.current_method.return_type if self.current_method else "void"
        if expected in (None, "void"):
            if expression is not None:
                self._error(
                    "Void method must not return a value",
                    *self._position_from_node(expression),
                )
            return
        if expression is None:
            self._error(
                f"Method '{self.current_method.name}' must return a value",
                *node.position(),
            )
            return
        self._check_compatible(expected, returned, expression, "return value")

    def _analyze_assignment(self, node):
        target = self._find_identifier_node(node)
        expression = self._first_expression(node, skip=target)
        if target is None:
            self._error("Assignment has no target", *node.position())
            return
        name, token = self._identifier_from_node(target)
        entry = self.symbols.lookup(name) if name else None
        if entry is None:
            line, column = self._position(token, target)
            self._error(
                f"Undeclared variable '{name}'",
                line,
                column,
            )
            target.annotate(data_type=ERROR_TYPE)
            declared = ERROR_TYPE
        else:
            declared = entry.data_type
            target.annotate(data_type=declared, symbol_entry=entry)
        actual = self._analyze_expression(expression) if expression is not None else ERROR_TYPE
        self._check_compatible(declared, actual, expression or node, name)

    def _analyze_expression(self, node):
        if node is None:
            return ERROR_TYPE
        symbol = self._symbol(node)
        if node.token is not None and not node.children:
            return self._analyze_token_leaf(node)

        if symbol in ("primary", "primaryexpression"):
            result = self._analyze_token_leaf(node)
            if result in (None, ERROR_TYPE) and node.children:
                result = self._analyze_expression(node.children[0])
            node.annotate(data_type=result)
            return result

        if symbol in ("identifier", "id", "identifierexpr", "variable"):
            name, token = self._identifier_from_node(node)
            entry = self.symbols.lookup(name) if name else None
            if entry is None:
                line, column = self._position(token, node)
                self._error(f"Undeclared variable '{name}'", line, column)
                node.annotate(data_type=ERROR_TYPE)
                return ERROR_TYPE
            node.annotate(data_type=entry.data_type, symbol_entry=entry)
            return entry.data_type

        if symbol in ("arrayaccess", "array", "index", "indexexpression", "indexaccess"):
            result = self._analyze_array_access(node)
            node.annotate(data_type=result)
            return result

        if symbol in ("memberaccess", "fieldaccess", "dot", "member"):
            result = self._analyze_member_access(node)
            node.annotate(data_type=result)
            return result

        if symbol in ("methodcall", "call", "callexpression", "functioncall"):
            result = self._analyze_method_call(node)
            node.annotate(data_type=result)
            return result

        if symbol in ("unary", "unaryexpression", "not", "negate"):
            result = self._analyze_unary(node)
            node.annotate(data_type=result)
            return result

        if symbol in ("postfix", "postfixexpression"):
            result = self._analyze_postfix(node)
            node.annotate(data_type=result)
            return result

        parts, operator_tokens = self._expression_parts(node)
        if len(parts) == 1 and not operator_tokens:
            node.annotate(data_type=parts[0][0])
            return parts[0][0]
        if parts:
            result = self._fold_binary(parts, operator_tokens, node)
            node.annotate(data_type=result)
            return result

        for child in node.children:
            self._analyze_expression(child)
        result = ERROR_TYPE
        node.annotate(data_type=result)
        return result

    def _analyze_token_leaf(self, node):
        token = node.token
        if token is None:
            return ERROR_TYPE
        token_type = token.type
        if token_type is TokenType.NUMBER:
            data_type = "float" if "." in token.lexeme else "int"
            node.annotate(data_type=data_type)
            return data_type
        if token_type is TokenType.STRING:
            data_type = "char" if token.lexeme.startswith("'") and len(token.lexeme) == 3 else "String"
            node.annotate(data_type=data_type)
            return data_type
        if token_type in (
            TokenType.BOOLEAN_LITERAL,
            TokenType.TRUE,
            TokenType.FALSE,
        ):
            node.annotate(data_type="boolean")
            return "boolean"
        if token_type is TokenType.IDENTIFIER:
            entry = self.symbols.lookup(token.lexeme)
            if entry is None:
                self._error(f"Undeclared variable '{token.lexeme}'", token.line, token.col)
                node.annotate(data_type=ERROR_TYPE)
                return ERROR_TYPE
            node.annotate(data_type=entry.data_type, symbol_entry=entry)
            return entry.data_type
        data_type = TYPE_TOKENS.get(token_type)
        if data_type:
            node.annotate(data_type=data_type)
            return data_type
        return ERROR_TYPE

    def _analyze_unary(self, node):
        operand = node.children[0] if node.children else None
        operand_type = self._analyze_expression(operand)
        operator = self._operator_token(node)
        lexeme = operator.lexeme if operator is not None else "-"
        if lexeme in ("!", "not"):
            if operand_type != "boolean" and operand_type != ERROR_TYPE:
                self._error(
                    f"Unary '{lexeme}' requires boolean operand, found '{operand_type}'",
                    *self._position(operator, node),
                )
                return ERROR_TYPE
            return "boolean"
        if operand_type not in NUMERIC_TYPES and operand_type != ERROR_TYPE:
            self._error(
                f"Unary '{lexeme}' requires numeric operand, found '{operand_type}'",
                *self._position(operator, node),
            )
            return ERROR_TYPE
        return operand_type

    def _analyze_postfix(self, node):
        if not node.children:
            return ERROR_TYPE
        base_node = node.children[0]
        result = self._analyze_expression(base_node)
        for child in node.children[1:]:
            symbol = self._symbol(child)
            if symbol in ("arrayaccess", "array", "index", "indexexpression", "indexaccess"):
                result = self._analyze_array_access(child, result)
            elif symbol in ("methodcall", "call", "callexpression", "functioncall"):
                result = self._analyze_method_call(child)
            elif symbol in ("memberaccess", "fieldaccess", "dot", "member"):
                name, token = self._identifier_from_node(child)
                entry = self.symbols.lookup(name, kind="field") if name else None
                if entry is None:
                    line, column = self._position(token, child)
                    self._error(f"Undeclared field '{name}'", line, column)
                    result = ERROR_TYPE
                else:
                    child.annotate(data_type=entry.data_type, symbol_entry=entry)
                    result = entry.data_type
            elif self._operator_token(child) is None:
                result = self._analyze_expression(child)
        return result

    def _analyze_array_access(self, node, base_type=None):
        if base_type is None:
            base = node.children[0] if node.children else None
            base_type = self._analyze_expression(base)
            candidates = node.children[1:]
        else:
            candidates = node.children
        index = None
        for child in candidates:
            if self._looks_like_expression(child):
                index = child
                break
        invalid_index = False
        if index is not None:
            index_type = self._analyze_expression(index)
            if index_type != "int" and index_type != ERROR_TYPE:
                self._error(
                    f"Array index must be int, found '{index_type}'",
                    *self._position_from_node(index),
                )
                invalid_index = True
        if invalid_index or base_type == ERROR_TYPE:
            return ERROR_TYPE
        if not base_type.endswith("[]"):
            if base_type != ERROR_TYPE:
                self._error(
                    f"Array access requires an array value, found '{base_type}'",
                    *self._position_from_node(node),
                )
            return ERROR_TYPE
        return base_type[:-2]

    def _analyze_member_access(self, node):
        if len(node.children) < 2:
            self._error("Member access has no name", *node.position())
            return ERROR_TYPE
        self._analyze_expression(node.children[0])
        name_node = node.children[1]
        name, token = self._identifier_from_node(name_node)
        entry = self.symbols.lookup(name, kind="field") if name else None
        if entry is None:
            line, column = self._position(token, name_node)
            self._error(f"Undeclared field '{name}'", line, column)
            name_node.annotate(data_type=ERROR_TYPE)
            return ERROR_TYPE
        name_node.annotate(data_type=entry.data_type, symbol_entry=entry)
        return entry.data_type

    def _analyze_method_call(self, node):
        name_node = self._find_identifier_node(node, skip_symbols=("arglist", "args", "arguments"))
        name, token = self._identifier_from_node(name_node) if name_node else (None, None)
        if not name:
            self._error("Method call has no name", *node.position())
            return ERROR_TYPE

        arg_list = self._find_child(node, ("arglist", "args", "arguments"))
        arg_nodes = []
        if arg_list is not None:
            for child in arg_list.children:
                if self._looks_like_expression(child):
                    arg_nodes.append(child)
        arg_types = [self._analyze_expression(arg) for arg in arg_nodes]

        entry = self.symbols.lookup_method(name, arg_types)
        if entry is None:
            entry = self.symbols.lookup(name, kind="method")
        if entry is None:
            line, column = self._position(token, name_node or node)
            self._error(f"Undeclared method '{name}'", line, column)
            node.annotate(data_type=ERROR_TYPE)
            return ERROR_TYPE

        if tuple(entry.params) != tuple(arg_types):
            self._error(
                f"Method '{name}' expects ({', '.join(entry.params)}), "
                f"found ({', '.join(arg_types)})",
                *self._position(token, name_node or node),
            )
            return ERROR_TYPE

        node.annotate(data_type=entry.return_type or "void", symbol_entry=entry)
        if name_node is not None:
            name_node.annotate(data_type=entry.return_type or "void", symbol_entry=entry)
        return entry.return_type or "void"

    def _expression_parts(self, node):
        parts = []
        operator_tokens = []
        if node.token is not None and node.token.type in (TokenType.MATHOP, TokenType.LOGOP):
            operator_tokens.append(node.token)
        for child in node.children:
            if self._symbol(child) in ("assign", "semicolon", "lpar", "rpar", "lcure", "rcur", "lcur", "rcur"):
                continue
            token = child.token
            if token is not None and token.type in (TokenType.ASSIGN, TokenType.SEMICOLON):
                continue
            if token is not None and token.type in (TokenType.MATHOP, TokenType.LOGOP):
                operator_tokens.append(token)
                continue
            if self._symbol(child) in ("operator", "op", "mathop", "logop"):
                if token is not None:
                    operator_tokens.append(token)
                continue
            if self._is_statement(child) or self._symbol(child) in ("type", "returntype"):
                continue
            parts.append((self._analyze_expression(child), child))
        return parts, operator_tokens

    def _fold_binary(self, parts, operator_tokens, node):
        result_type = parts[0][0]
        for index, (right_type, right_node) in enumerate(parts[1:], start=1):
            operator = operator_tokens[index - 1] if index - 1 < len(operator_tokens) else None
            result_type = self._binary_result(
                result_type,
                right_type,
                operator,
                right_node,
            )
        return result_type

    def _binary_result(self, left, right, operator, node):
        lexeme = operator.lexeme if operator is not None else "+"
        position = self._position(operator, node)
        if ERROR_TYPE in (left, right):
            return ERROR_TYPE
        if lexeme in ARITHMETIC_OPERATORS:
            if lexeme == "+" and (left == "String" or right == "String"):
                return "String"
            if left not in NUMERIC_TYPES or right not in NUMERIC_TYPES:
                self._error(
                    f"Operator '{lexeme}' requires numeric operands, found '{left}' and '{right}'",
                    *position,
                )
                return ERROR_TYPE
            return "float" if "float" in (left, right) else "int"
        if lexeme in COMPARISON_OPERATORS:
            if left == right or (left in NUMERIC_TYPES and right in NUMERIC_TYPES):
                return "boolean"
            self._error(
                f"Operator '{lexeme}' cannot compare '{left}' and '{right}'",
                *position,
            )
            return ERROR_TYPE
        if lexeme in LOGICAL_OPERATORS:
            if left == "boolean" and right == "boolean":
                return "boolean"
            self._error(
                f"Operator '{lexeme}' requires boolean operands, found '{left}' and '{right}'",
                *position,
            )
            return ERROR_TYPE
        self._error(f"Unsupported operator '{lexeme}'", *position)
        return ERROR_TYPE

    def _check_compatible(self, expected, actual, node, context):
        if expected in (None, "unknown", ERROR_TYPE) or actual in (None, "unknown", ERROR_TYPE):
            return True
        if expected == actual:
            return True
        if expected == "float" and actual == "int":
            return True
        line, column = self._position_from_node(node)
        self._error(
            f"Type mismatch: '{context}' is declared as {expected}, "
            f"but a {actual} value was provided",
            line,
            column,
        )
        return False

    def _check_boolean(self, actual, node, context):
        if actual in (ERROR_TYPE, "boolean"):
            return
        line, column = self._position_from_node(node)
        self._error(
            f"{context.capitalize()} condition must be boolean, found '{actual}'",
            line,
            column,
        )

    def _params(self, node):
        if node is None:
            return []
        params = []
        pending_type = None
        for child in node.children:
            symbol = self._symbol(child)
            if symbol in TYPE_SYMBOLS:
                pending_type = self._type_of(child)
                continue
            if symbol in ("param", "parameter", "paramdecl", "parameterdecl", "formalparam"):
                param_type = self._type_of(child)
                name, token = self._find_identifier(child)
                if name:
                    params.append((name, param_type, token))
                continue
            if child.token is not None and child.token.type is TokenType.IDENTIFIER:
                param_type = pending_type or self._type_of(child)
                params.append((child.token.lexeme, param_type, child.token))
                pending_type = None
        return params

    def _modifiers(self, node):
        modifiers_node = self._find_child(node, ("modifiers", "modifier"))
        if modifiers_node is None:
            return ()
        return tuple(
            token.lexeme.lower()
            for token in modifiers_node.tokens()
            if token.type in (
                TokenType.PUBLIC,
                TokenType.PRIVATE,
                TokenType.PROTECTED,
                TokenType.STATIC,
            )
        )

    def _declare(self, name, kind, data_type, line, column, **extra):
        entry = SymbolEntry(
            name=name,
            kind=kind,
            data_type=data_type,
            scope=self.symbols.current_scope.qualified_name,
            line=line,
            column=column,
            **extra,
        )
        try:
            return self.symbols.declare(name, entry)
        except SemanticError as exc:
            self.errors.append(exc)
            return entry

    def _error(self, message, line, column):
        self.errors.append(SemanticError(message, line, column))

    def _has_main(self):
        for scope in self.symbols.all_scopes:
            for entry in scope.entries():
                if (
                    entry.kind == "method"
                    and entry.name == "main"
                    and not entry.params
                    and entry.return_type == "void"
                    and "public" in entry.modifiers
                    and "static" in entry.modifiers
                ):
                    return True
        return False

    def _always_returns(self, node):
        if node is None:
            return False
        symbol = self._symbol(node)
        if symbol in ("returnstmt", "return", "returnstatement"):
            return True
        if symbol in ("ifstmt", "if", "ifstatement"):
            then_branch, else_branch = self._if_branches(node)
            if then_branch is None:
                return False
            if else_branch is not None:
                return self._always_returns(then_branch) and self._always_returns(else_branch)
            condition = self._if_condition(node)
            return self._is_literal_true(condition) and self._always_returns(then_branch)
        children = [
            child for child in node.children
            if self._is_statement(child) or self._is_declaration(child)
        ]
        return any(self._always_returns(child) for child in children)

    def _if_condition(self, node):
        return self._first_expression(node, skip_symbols=("elsebranch", "elsestmt", "elsestatement"))

    def _is_literal_true(self, node):
        if node is None:
            return False
        token = node.token
        if token is not None:
            if token.type is TokenType.TRUE:
                return True
            if token.type is TokenType.BOOLEAN_LITERAL and token.lexeme == "true":
                return True
        symbol = self._symbol(node)
        if "unary" in symbol and node.children:
            child = node.children[0]
            child_token = child.token
            if child_token is not None and child_token.type in (TokenType.FALSE, TokenType.BOOLEAN_LITERAL):
                return bool(node.token and node.token.lexeme in ("!", "not")) and child_token.lexeme == "false"
        return False

    def _if_branches(self, node):
        then_branch = None
        else_branch = None
        seen_else = False
        for child in node.children:
            symbol = self._symbol(child)
            if symbol in ("elsebranch", "elsestmt", "elsestatement"):
                else_branch = child.children[-1] if len(child.children) == 1 else child
                seen_else = True
                continue
            if child.token is not None and child.token.type is TokenType.ELSE:
                seen_else = True
                continue
            if not self._is_statement(child):
                continue
            if seen_else:
                else_branch = child
            elif then_branch is None:
                then_branch = child
            else:
                else_branch = child
        return then_branch, else_branch

    def _first_expression(self, node, skip=None, skip_symbols=()):
        ignored_symbols = {
            "assign", "semicolon", "lpar", "rpar", "lcure", "rcur", "lcur", "rcur",
            "forinit", "forupdate", "block", "stmtlist", "statementlist", "statement", "stmt",
            "elsebranch", "elsestmt", "elsestatement",
        } | set(skip_symbols)
        for child in node.children:
            if child is skip or self._symbol(child) in ignored_symbols:
                continue
            if child.token is not None and child.token.type in (
                TokenType.ASSIGN,
                TokenType.SEMICOLON,
                TokenType.LPAR,
                TokenType.RPAR,
            ):
                continue
            if self._looks_like_expression(child):
                return child
        return None

    def _looks_like_expression(self, node):
        symbol = self._symbol(node)
        if any(part in symbol for part in ("forinit", "forupdate", "block", "stmt", "decl")):
            return False
        if any(part in symbol for part in ("expression", "expr", "condition", "initializer", "assign")):
            return True
        if self._identifier_from_node(node)[0]:
            return True
        token = node.token
        if token is None:
            return False
        return token.type in (
            TokenType.NUMBER,
            TokenType.STRING,
            TokenType.BOOLEAN_LITERAL,
            TokenType.TRUE,
            TokenType.FALSE,
            TokenType.MATHOP,
            TokenType.LOGOP,
        )

    def _is_statement(self, node):
        symbol = self._symbol(node)
        return any(part in symbol for part in ("stmt", "statement", "block", "body"))

    def _is_declaration(self, node):
        symbol = self._symbol(node)
        return any(part in symbol for part in ("decl", "vardecl", "field", "method", "class"))

    def _find_child(self, node, symbols):
        wanted = {symbol.lower() for symbol in symbols}
        for child in node.children:
            if self._symbol(child) in wanted:
                return child
        return None

    def _find_identifier_node(self, node, skip_symbols=()):
        skipped = {symbol.lower() for symbol in skip_symbols} | TYPE_SYMBOLS | {
            "modifiers", "modifier", "block", "stmtlist", "statementlist",
        }
        for child in node.children:
            if self._symbol(child) in NAME_SYMBOLS and child.token is not None:
                return child
        for child in node.children:
            if self._symbol(child) in skipped:
                continue
            if child.token is not None and child.token.type in NAME_TOKEN_TYPES:
                return child
        for child in node.children:
            if self._symbol(child) in skipped:
                continue
            found = self._find_identifier_node(child, skip_symbols)
            if found is not None:
                return found
        return None

    def _identifier_from_node(self, node):
        if node is None:
            return None, None
        if node.token is not None and node.token.type in NAME_TOKEN_TYPES:
            return node.token.lexeme, node.token
        found = self._find_identifier_node(node)
        if found is None:
            return None, None
        return found.token.lexeme, found.token

    def _find_identifier(self, node):
        found = self._find_identifier_node(node)
        if found is None:
            return None, None
        return found.token.lexeme, found.token

    def _type_of(self, node):
        attributes = getattr(node, "attributes", {})
        if attributes.get("data_type"):
            return attributes["data_type"]
        if attributes.get("type"):
            return attributes["type"]
        if getattr(node, "data_type", None) and node.data_type not in ("unknown", ERROR_TYPE):
            return node.data_type
        type_node = self._find_child(node, TYPE_SYMBOLS)
        if type_node is not None:
            return self._type_of(type_node)
        if node.token is not None:
            mapped = TYPE_TOKENS.get(node.token.type)
            if mapped:
                return mapped
        parts = []
        has_array_suffix = False
        for child in node.children:
            if child.token is not None and child.token.type is TokenType.LSQU:
                has_array_suffix = True
                continue
            if child.token is not None and child.token.type is TokenType.RSQU:
                continue
            if child.token is not None and (
                child.token.type in TYPE_TOKENS or child.token.type in NAME_TOKEN_TYPES
            ):
                parts.append(self._type_of(child))
            elif self._symbol(child) in TYPE_SYMBOLS:
                parts.append(self._type_of(child))
        if parts:
            result = "".join(parts)
            return result + "[]" if has_array_suffix else result
        return "unknown"

    def _operator_token(self, node):
        if node.token is not None and node.token.type in (TokenType.MATHOP, TokenType.LOGOP):
            return node.token
        for child in node.children:
            if child.token is not None and child.token.type in (TokenType.MATHOP, TokenType.LOGOP):
                return child.token
        return None

    def _position(self, token, fallback_node):
        if token is None:
            return fallback_node.position() if fallback_node is not None else (0, 0)
        return token.line, token.col

    def _position_from_node(self, node):
        if node is None:
            return 0, 0
        return node.position()

    @staticmethod
    def _symbol(node):
        return getattr(node, "symbol", "").lower()
