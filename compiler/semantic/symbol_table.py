from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Union

from compiler.errors import SemanticError


@dataclass
class SymbolEntry:
    name: str
    kind: str
    data_type: str
    scope: str
    line: int
    column: int
    params: Sequence[str] = field(default_factory=tuple)
    return_type: Optional[str] = None
    signature: str = ""
    modifiers: Sequence[str] = field(default_factory=tuple)

    @property
    def col(self):
        return self.column

    def __str__(self):
        return (
            f"{self.name} ({self.kind}:{self.data_type}) "
            f"declared at line {self.line}, column {self.column}"
        )


@dataclass
class Scope:
    name: str
    kind: str
    parent: Optional["Scope"] = None
    symbols: Dict[str, SymbolEntry] = field(default_factory=dict)
    children: List["Scope"] = field(default_factory=list)

    @property
    def qualified_name(self):
        if self.parent is None:
            return self.name
        return f"{self.parent.qualified_name}.{self.name}"

    def entries(self):
        return list(self.symbols.values())


class SymbolTable:
    def __init__(self, parent=None):
        self.parent = parent
        self.root_scope = Scope("global", "global")
        self.scopes: List[Scope] = [self.root_scope]
        self.all_scopes: List[Scope] = [self.root_scope]

    @property
    def current_scope(self):
        return self.scopes[-1]

    @property
    def current(self):
        return self.current_scope

    def enter_scope(self, name=None, kind="block"):
        index = sum(1 for scope in self.all_scopes if scope.kind == kind) + 1
        scope = Scope(name or f"{kind}{index}", kind, self.current_scope)
        self.current_scope.children.append(scope)
        self.scopes.append(scope)
        self.all_scopes.append(scope)
        return scope

    def exit_scope(self):
        if len(self.scopes) > 1:
            self.scopes.pop()

    def declare(self, name: str, symbol: Union[SymbolEntry, Dict]) -> SymbolEntry:
        if isinstance(symbol, dict):
            entry = SymbolEntry(
                name=name,
                kind=symbol.get("kind", "variable"),
                data_type=symbol.get("data_type", symbol.get("type", "unknown")),
                scope=symbol.get("scope", self.current_scope.qualified_name),
                line=int(symbol.get("line", 0)),
                column=int(symbol.get("column", symbol.get("col", 0))),
                params=tuple(symbol.get("params", ())),
                return_type=symbol.get("return_type"),
                signature=symbol.get("signature", ""),
                modifiers=tuple(symbol.get("modifiers", ())),
            )
        else:
            entry = symbol
            entry.name = name
            if not entry.scope:
                entry.scope = self.current_scope.qualified_name

        key = self._key(entry)
        existing = self.current_scope.symbols.get(key)
        if existing is not None:
            raise SemanticError(
                f"{entry.kind.capitalize()} '{name}' is already declared in this scope "
                f"(first declared at line {existing.line}, column {existing.column})",
                entry.line,
                entry.column,
            )
        self.current_scope.symbols[key] = entry
        return entry

    def lookup(self, name: str, kind=None) -> Optional[SymbolEntry]:
        scope = self.current_scope
        while scope is not None:
            for entry in scope.symbols.values():
                if entry.name == name and (kind is None or entry.kind == kind):
                    return entry
            scope = scope.parent
        return None

    def lookup_local(self, name: str, kind=None) -> Optional[SymbolEntry]:
        for entry in self.current_scope.symbols.values():
            if entry.name == name and (kind is None or entry.kind == kind):
                return entry
        return None

    def lookup_method(self, name: str, arg_types=None) -> Optional[SymbolEntry]:
        scope = self.current_scope
        while scope is not None:
            for entry in scope.symbols.values():
                if entry.kind != "method" or entry.name != name:
                    continue
                if arg_types is None or tuple(entry.params) == tuple(arg_types):
                    return entry
            scope = scope.parent
        return None

    def dump(self):
        lines = ["Symbol Table"]
        for scope in self.all_scopes:
            lines.append(f"Scope: {scope.qualified_name} ({scope.kind})")
            if not scope.symbols:
                lines.append("  (empty)")
                continue
            lines.append(
                f"  {'Name':<18} {'Kind':<10} {'Type':<10} "
                f"{'Scope':<28} {'Declared':<18} Params / Returns"
            )
            for entry in scope.symbols.values():
                params = ", ".join(entry.params) if entry.params else "-"
                returns = entry.return_type if entry.return_type is not None else "-"
                lines.append(
                    f"  {entry.name:<18} {entry.kind:<10} {entry.data_type:<10} "
                    f"{entry.scope:<28} "
                    f"line {entry.line}, column {entry.column:<8} "
                    f"{params} / {returns}"
                )
        return "\n".join(lines)

    def print_dump(self):
        print(self.dump())

    @staticmethod
    def _key(entry: SymbolEntry):
        if entry.kind == "method":
            signature = entry.signature or ",".join(entry.params)
            return f"{entry.name}({signature})"
        return entry.name
