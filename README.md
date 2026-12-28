# Mini Java Compiler

CSCI415 - Compiler Design (Fall 2026). Team project.

A hand-written lexer, recursive-descent parser, and semantic analyzer for a
simplified Java-like language ("Mini Java"). The code is organized as a normal
compiler pipeline — lexer, parser, AST, semantic — and each section is assigned
to one of five members. See [PROJECT.md](PROJECT.md) for the assignments.

> Rule: no ready-made lexer/parser libraries. Everything is written by hand.

## Repo layout

```
main.py                    Single CLI entry point
compiler/
  tokens.py                Shared Token / TokenType contract
  errors.py                Lexer reporter + syntax/semantic error types
  cli.py                   Stage driver: lex -> parse -> tree -> semantic
  lexer/                   Scanner, keywords, identifiers, literals,
                           operators, comments, identifier symbol table
  parser/                  Base navigation, Parser assembly, and grammar
                           sections: declarations, statements, expressions
  ast/                     Parse tree nodes and printer
  semantic/                Scope table and semantic analyzer
inputs/valid/              Valid Mini Java programs
inputs/invalid/            Programs with syntax errors
tests/                     Unit, integration, structure, and pipeline tests
docs/                      Design documentation
PROJECT.md                 Five-member section assignments and workflow
project-specs-phase-1.pdf  Phase 1 specification
Project Guidelines phase2.pdf  Phase 2/3 specification
```

## Sections and owners (Phase 2/3)

| Member | Section | Assigned Phase 2 (Syntax) tasks | Assigned Phase 3 (Semantic) tasks |
|---|---|---|---|
| 1 | Core and integration | Keep hand-written recursive-descent pipeline stable; ensure parser consumes Phase 1 token stream, lexical errors are still reported, and parser does not crash on lexical errors; integrate parse/semantic CLI stages and exit codes. | Integrate semantic pass over Phase 2 parse tree; keep end-to-end CLI/reporting flow working; coordinate shared-contract changes. |
| 2 | Identifiers and declarations | Implement declaration grammar: `Program`, `ClassDecl`, `MemberList`, `Member`, `FieldDecl`, `MethodDecl`, `MethodName`, `ReturnType`, `Modifiers`, `Type`, `ParamList`; support Phase 1 keywords/tokens in declarations. | Provide declaration/name metadata needed for symbol table (class/field/method/parameter names, declaration positions/types/signature parts); keep identifier/keyword handling consistent. |
| 3 | Literals and statements | Implement statement grammar: `Block`, `StmtList`, `Statement`, `IfStmt`, `WhileStmt`, `ForStmt`, `ReturnStmt`, `VarDecl`, `AssignStmt`, `ExprStmt`, `ForInit`, `ForUpdate`; resolve dangling-else (bind `else` to nearest unmatched `if`); handle missing braces/semicolons/conditions as syntax errors. | Add statement-scope hooks/AST shape needed for block scope creation and checks (if/while/for/block scopes, return/condition nodes). |
| 4 | Operators and expressions | Implement full `Expression` structure (no left recursion): precedence/associativity for math/logical/comparison operators, unary/postfix/primary, parentheses, NUMBER/STRING/BOOLEAN literals, identifiers, array access (`[]`), method calls (`.` + args), `ArgList`; support nested/compound expressions. | Preserve expression node/type context needed for semantic checks (operator operands, call args, array index targets, literal/identifier nodes). |
| 5 | Diagnostics, AST, semantics, tests, and report | Build printable parse tree showing hierarchical derivation (consumed by Phase 3); keep syntax error format (`line`, `column`, expected vs found); implement panic-mode recovery/synchronization (`;`, `}`, statement-start keywords/type keywords) so parsing continues and reports multiple errors; add/maintain valid/invalid syntax inputs and parser/AST tests; document grammar, parsing technique, parse-tree structure, and recovery. | Implement hierarchical symbol table (global/class/method/block scopes; entries: name, kind, type, scope, decl line/col, method params/return); enforce semantic rules (declaration-before-use, scope access, redeclaration/shadowing rules, method existence + `public static void main`, literal typing, type compatibility/widening, assignment compatibility, operator typing, boolean conditions, return checks, call arg count/type checks, array index int/type checks); on success print success message + symbol table dump + annotated parse tree (types/semantic links); on errors report line/col and continue with error type to avoid cascading; add semantic test inputs and finalize Phase 2/3 report. |

Only edit files in your own section. Ask Member 1 before changing shared files.

### Phase 2/3 requirement checklist (from project PDFs)

- [x] Phase 2: parser consumes Phase 1 tokens; lexical errors still reported; parser does not crash
- [x] Phase 2: hand-written parser (no parser-generator libs) with chosen technique (recursive descent recommended)
- [x] Phase 2: build printable parse tree showing grammar derivation (used by Phase 3)
- [x] Phase 2: grammar covers class/members/fields/methods/blocks/if-else/while/for/return/assign/expr statements and full expressions
- [x] Phase 2: expression precedence/associativity, parentheses, literals, identifiers, array access, method calls
- [x] Phase 2: dangling-else resolved; no left recursion
- [x] Phase 2: syntax errors report line/column and expected-vs-found; panic-mode recovery continues parsing
- [x] Phase 2 deliverables: source + valid/invalid Mini Java inputs + brief report (grammar, technique, parse-tree structure, error recovery)
- [x] Phase 3: semantic analyzer consumes Phase 2 parse tree
- [x] Phase 3: hierarchical symbol table (class/method/block scopes) with required entry fields
- [x] Phase 3: checks for declaration-before-use, scope rules, redeclaration/shadowing, method existence/`main`
- [x] Phase 3: checks for literal typing, declaration/assignment compatibility, operator typing, boolean conditions, return rules, call args, array indexing
- [x] Phase 3: success outputs symbol table dump + annotated parse tree (types/semantic links)
- [x] Phase 3: semantic errors include line/column and continue (error type to avoid cascading)
- [x] Phase 3 deliverables: full source (Phases 1-3) + semantic test programs + brief report

Phase status (current code): Phase 1-3 are implemented. Panic-mode recovery in
`parse_program`, `parse_member_list`, and `parse_stmt_list` collects multiple
syntax errors, and the default CLI runs the full pipeline and reports syntax
or semantic errors with exit code 1. Semantic analysis supports widening from
`int` to `float` and optional String concatenation with `+`.

## Token contract

`compiler/tokens.py` is the single contract for every section. Lexer helpers emit
`lexer.emit(type, lexeme, line, col)`; grammar rules navigate with `self.current`,
`self.match(...)`, `self.expect(...)`, and `self.synchronize()`.

- Keywords: `CLASS PUBLIC PRIVATE PROTECTED STATIC VOID INT FLOAT BOOLEAN CHAR STRING_TYPE IF ELSE WHILE FOR RETURN MAIN`
- `IDENTIFIER`, `NUMBER`, `STRING`, `BOOLEAN_LITERAL` (`true`/`false`)
- Operators: `ASSIGN`, `MATHOP`, `LOGOP`; delimiters: `LPAR RPAR LCUR RCUR LSQU RSQU SEMICOLON COMMA DOT`
- `EOF`, `ERROR`

`BOOLEAN_TYPE` aliases `BOOLEAN`, and `TRUE`/`FALSE` alias `BOOLEAN_LITERAL`.
`Token.col` is canonical; `Token.column` is an alias.

`Parser` inherits the three grammar mixins plus `ParserBase`; mixin methods call
each other through `self`, so no section imports another member's grammar file.

## Phase 2/3 rules to keep

- Syntax errors read `Syntax Error: Expected ';' but found 'if' at line 4, column 9`.
- `ParserBase.synchronize()` stops at `;`, `}`, statement-start keywords, type keywords, or `EOF`; parse loops catch `MiniJavaSyntaxError`, record errors, synchronize, and continue.
- `if/else` binds to the nearest unmatched `if`; expression rules must not be left-recursive.
- Semantic analysis consumes the `ParseTreeNode` tree built in `compiler/ast/`.
- Lexical errors are reported without crashing the parser.

## Run

```bash
python3 main.py --tokens tests/sample1.mj
python3 main.py --tokens inputs/valid/example.minijava
python3 main.py inputs/valid/example.minijava
```

`--tokens` runs the lexer only; `--parse` stops after printing the parse tree.
The default pipeline prints the success message, symbol-table dump, and
annotated parse tree on success. Usage/read errors exit 2, and
lexical/syntax/semantic errors exit 1.

## Tests

```bash
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s tests/integration -v
python3 -m pytest -q tests
```

## Deliverables checklist

- [x] Phase 1 lexer complete
- [x] Compiler organized into stages with five member assignments
- [x] Single CLI wiring the full pipeline
- [x] Grammar methods implemented (Members 2-4)
- [x] Parse tree construction/printing completed (Member 5)
- [x] Semantic checks completed (Member 5)
- [x] Phase 2/3 inputs and report finalized (Member 5)
