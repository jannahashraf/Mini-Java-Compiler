# Project organization

The code is organized by compiler stage, not by owner. Each stage is a section
of the project; each section has exactly one owner. Only the owner edits the
files listed for that section, so six people can work in parallel without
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
| 5 | Diagnostics, comments, and AST | `compiler/errors.py`, `compiler/lexer/comments.py`, `compiler/ast/*`, `docs/*` | Comment skipping, diagnostics, parse tree nodes/printing, parser/semantic-facing docs |
| 6 | Semantic analysis, tests, and report | `compiler/semantic/*`, `tests/*`, `inputs/*`, `REPORT.md` | Scope/symbol checks, semantic analyzer, Phase 2/3 test coverage, inputs, report |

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

### Member 5 — Diagnostics, comments, and AST
- Phase 2: build/print parse tree that explicitly shows hierarchical derivation (input to Phase 3).
- Phase 2: keep syntax error reporting format with line/column and expected-vs-found.
- Phase 2: wire panic-mode recovery using synchronizing tokens (`;`, `}`, statement-start keywords/type keywords) so parsing continues.
- Phase 3: support semantic error formatting hooks/annotated tree output plumbing (no crashes/cascading crashes).

### Member 6 — Semantic analysis, tests, and report
- Phase 2: add valid/invalid syntax input programs and tests; document grammar, parsing technique, parse-tree structure, and recovery in report/docs.
- Phase 3: implement hierarchical symbol table (global/class/method/block scopes; entries include name, kind, type, scope, decl line/col, method params/return type).
- Phase 3: enforce rules: declaration-before-use, scope accessibility, redeclaration/shadowing rules, method existence and `public static void main`, literal typing, declaration/assignment compatibility (incl. int->float widening), operator typing, boolean conditions for if/while/for, return type/path rules, method call arg count/type checks, array index int/type checks.
- Phase 3: on success emit success message + symbol-table dump per scope + annotated parse tree (types/semantic links).
- Phase 3: report semantic errors with line/column and continue using error type to avoid cascading; add semantic test inputs and finalize Phase 2/3 report.

## Section boundaries

- The lexer emits `Token` values in source order and ends with `TokenType.EOF`.
  Lexical errors are recorded by `LexerErrorReporter` and never raise.
- The parser receives only non-`ERROR` tokens. Grammar mixins call each other
  through `self`; no section imports another member's grammar file.
- `Parser` combines the three grammar mixins plus `ParserBase`. Error recovery
  uses `ParserBase.synchronize()`.
- Member 5 builds/prints the `ParseTreeNode` tree; Member 6's `compiler/semantic/analyzer.py`
  consumes that tree. `Token.col` and `Token.column` are the same value.

## Workflow

1. Work on your own section only; every grammar rule is a stub in your own file.
2. Branch from `main`, implement your section, add tests under `tests/`, open a PR.
3. Keep `python3 -m pytest -q tests` green before merging.
4. Run the whole pipeline with `python3 main.py inputs/valid/example.minijava`.
   Use `--tokens` to stop after lexing and `--parse` to stop after tree printing.

## Phase 2/3 status (checked against code)

- Phase 1 complete: lexer/token contract/tests present.
- Phase 2 missing: grammar methods in `compiler/parser/declarations.py`, `statements.py`, `expressions.py` are stubs; no parse-tree-producing grammar flow yet.
- Phase 2 partial infra: syntax error type/format and `synchronize()` exist, but recovery is not wired into grammar.
- Phase 3 missing: `compiler/semantic/analyzer.py` and `compiler/semantic/symbol_table.py` are stubs (no scopes/entries/checks/output).
- Deliverables pending: only 1 valid + 1 invalid input; `REPORT.md` is Phase 1-only; no semantic test inputs/report sections.

## Shared CLI stages

| Command | Stages run |
|---|---|
| `python3 main.py --tokens <file>` | lexer only |
| `python3 main.py --parse <file>` | lexer + parser + tree print |
| `python3 main.py <file>` | lexer + parser + tree print + semantic analysis |

Exit codes: `2` for usage/read errors, `1` for lexical/syntax/semantic errors,
`0` on success.
