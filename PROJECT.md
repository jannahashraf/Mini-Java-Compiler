# Project organization

The code is organized by compiler stage, not by owner. Each stage is a section
of the project; each section has exactly one owner. Only the owner edits the
files listed for that section, so five people can work in parallel without
colliding.

```
source file
    |
    v
compiler/lexer/     tokens + identifier table      lexer symbol table
    |
    v
compiler/parser/    parse tree (ParseTreeNode)
    |
    v
compiler/ast/       tree printing
    |
    v
compiler/semantic/  scope checks
```

`compiler/tokens.py`, `compiler/errors.py` and `compiler/cli.py` are the shared
spine: every section imports them, so changes there need sign-off from Member 1
and a note to the whole team.

## Section assignments

| Member | Section | Files owned | Responsibility |
|---|---|---|---|
| 1 | Core and integration | `main.py`, `compiler/cli.py`, `compiler/tokens.py`, `compiler/lexer/scanner.py`, `compiler/parser/base.py`, `compiler/parser/parser.py` | Token/error contracts, character reader, token navigation, parser assembly, CLI, merges |
| 2 | Identifiers and declarations | `compiler/lexer/keywords.py`, `compiler/lexer/identifiers.py`, `compiler/lexer/symbol_table.py`, `compiler/parser/declarations.py` | Keywords, identifier classification, first-occurrence table, program/class/field/method/type grammar |
| 3 | Literals and statements | `compiler/lexer/literals.py`, `compiler/parser/statements.py` | Numbers, strings, blocks, control flow, returns, local declarations, assignments |
| 4 | Operators and expressions | `compiler/lexer/operators.py`, `compiler/parser/expressions.py` | Longest-match operators/delimiters, precedence chain, calls, arrays, argument lists |
| 5 | Diagnostics, AST, semantics, tests, and report | `compiler/errors.py`, `compiler/lexer/comments.py`, `compiler/ast/*`, `compiler/semantic/*`, `tests/*`, `inputs/*`, `docs/*`, `REPORT.md` | Comments/diagnostics, parse tree, semantic analyzer/symbol table, tests/inputs, report/docs |

## Phase 2/3 task assignment (by requirement)

### Member 1 — Core and integration
- Phase 2: keep hand-written recursive-descent pipeline stable; parser consumes Phase 1 token stream; lexical errors still reported and parser does not crash.
- Phase 2: keep shared token/navigation contract compatible with parser stages (`--tokens`, `--parse`, full run).
- Phase 3: integrate semantic analyzer over Phase 2 parse tree and keep CLI/error flow consistent.

### Member 2 — Identifiers and declarations
- Phase 2: implement `parse_program`, `parse_class_decl`, `parse_member_list`, `parse_member`, `parse_field_decl`, `parse_method_decl`, `parse_method_name`, `parse_return_type`, `parse_modifiers`, `parse_type`, `parse_param_list`.
- Phase 2: support required declaration keywords/tokens from Phase 1 in grammar.
- Phase 3: expose declaration metadata needed by symbol table (class/field/method/parameter names, kinds, types/signature parts, declaration line/column).

### Member 3 — Literals and statements
- Phase 2: implement `parse_block`, `parse_stmt_list`, `parse_statement`, `parse_if_stmt`, `parse_while_stmt`, `parse_for_stmt`, `parse_return_stmt`, `parse_var_decl`, `parse_assign_stmt`, `parse_expr_stmt`, `parse_for_init`, `parse_for_update`.
- Phase 2: resolve dangling-else (bind to nearest unmatched `if`); detect missing semicolon/brace/condition syntax errors.
- Phase 3: provide statement/block structure suitable for method/block scope checks and return/condition validation.

### Member 4 — Operators and expressions
- Phase 2: implement full expression grammar with no left recursion and clear precedence/associativity (math/comparison/logical as supported).
- Phase 2: support nested/compound expressions, parentheses, literals (`NUMBER`/`STRING`/boolean), identifiers, array access (`[]`), method calls (`.`/args), and `parse_arg_list`.
- Phase 3: preserve expression/operator/call/index node details needed for type checking.

### Member 5 — Diagnostics, AST, semantics, tests, and report
- Phase 2: build/print parse tree that explicitly shows hierarchical derivation (input to Phase 3).
- Phase 2: keep syntax error reporting format with line/column and expected-vs-found.
- Phase 2: wire panic-mode recovery using synchronizing tokens (`;`, `}`, statement-start keywords/type keywords) so parsing continues.
- Phase 2 deliverables: add valid/invalid syntax input programs and tests; document grammar, parsing technique, parse-tree structure, and recovery in report/docs.
- Phase 3: implement hierarchical symbol table (global/class/method/block scopes; entries include name, kind, type, scope, decl line/col, method params/return type).
- Phase 3: enforce rules: declaration-before-use, scope accessibility, redeclaration/shadowing rules, method existence and `public static void main`, literal typing, declaration/assignment compatibility (incl. int->float widening), operator typing, boolean conditions for if/while/for, return type/path rules, method call arg count/type checks, array index int/type checks.
- Phase 3: on success emit success message + symbol-table dump per scope + annotated parse tree (types/semantic links).
- Phase 3: report semantic errors with line/column and continue using error type to avoid cascading.
- Phase 3 deliverables: add semantic test inputs and finalize Phase 2/3 report (symbol table design, semantic rules, error detection/reporting examples).

## Section boundaries

- The lexer emits `Token` values in source order and ends with `TokenType.EOF`.
  Lexical errors are recorded by `LexerErrorReporter` and never raise.
- The parser receives only non-`ERROR` tokens. Grammar mixins call each other
  through `self`; no section imports another member's grammar file.
- `Parser` combines the three grammar mixins plus `ParserBase`. Error recovery
  uses `ParserBase.synchronize()`.
- Member 5 builds/prints the `ParseTreeNode` tree and implements semantic analysis
  that consumes that tree. `Token.col` and `Token.column` are the same value.

## Workflow

1. Work on your own section only; keep the shared token/AST contracts stable.
2. Branch from `main`, implement your section, add tests under `tests/`, open a PR.
3. Keep `python3 -m pytest -q tests` green before merging.
4. Run the whole pipeline with `python3 main.py inputs/valid/example.minijava`.
   Use `--tokens` to stop after lexing and `--parse` to stop after tree printing.

## Phase 2/3 status (checked against code)

- Phase 1 complete: lexer/token contract/tests present.
- Phase 2 implemented: recursive-descent grammar in `compiler/parser/`, printable parse tree in `compiler/ast/`, and wired panic-mode recovery (`ParserBase.synchronize()` called from `parse_program`, `parse_member_list`, `parse_stmt_list`) that reports multiple syntax errors.
- Phase 3 implemented: scoped symbol table, semantic checks, multiple-error reporting, symbol-table dump, and annotated parse-tree output in `compiler/semantic/`; supports `int`->`float` widening and optional `+` String concatenation.
- Deliverables present: valid/invalid syntax and semantic inputs in `inputs/`, `tests/test_semantic.py`, `tests/test_syntax.py`, CLI recovery tests, and Phase 2/3 sections in `REPORT.md`.

## Shared CLI stages

| Command | Stages run |
|---|---|
| `python3 main.py --tokens <file>` | lexer only |
| `python3 main.py --parse <file>` | lexer + parser + tree print |
| `python3 main.py <file>` | lexer + parser + semantic analysis + annotated tree print |

Exit codes: `2` for usage/read errors, `1` for lexical/syntax/semantic errors,
`0` on success.
