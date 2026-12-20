from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional

from compiler.tokens import Token


@dataclass
class ParseTreeNode:
    symbol: str
    token: Optional[Token] = None
    children: List["ParseTreeNode"] = field(default_factory=list)
    attributes: Dict[str, Any] = field(default_factory=dict)
    data_type: Optional[str] = None
    symbol_entry: Optional[Any] = None

    def add(self, child: "ParseTreeNode") -> "ParseTreeNode":
        self.children.append(child)
        return child

    def annotate(self, data_type=None, symbol_entry=None, **attributes) -> "ParseTreeNode":
        if data_type is not None:
            self.data_type = data_type
        if symbol_entry is not None:
            self.symbol_entry = symbol_entry
        self.attributes.update(attributes)
        return self

    def find_child(self, symbol: str) -> Optional["ParseTreeNode"]:
        wanted = symbol.lower()
        for child in self.children:
            if child.symbol.lower() == wanted:
                return child
        return None

    def find_all(self, symbol: str) -> List["ParseTreeNode"]:
        wanted = symbol.lower()
        return [child for child in self.children if child.symbol.lower() == wanted]

    def tokens(self) -> Iterator[Token]:
        if self.token is not None:
            yield self.token
        for child in self.children:
            yield from child.tokens()

    def position(self):
        for token in self.tokens():
            return token.line, token.col
        return 0, 0


def make_node(symbol: str, *children: ParseTreeNode, **attributes) -> ParseTreeNode:
    node = ParseTreeNode(symbol)
    for child in children:
        node.add(child)
    node.attributes.update(attributes)
    return node


def make_leaf(symbol: str, token: Optional[Token] = None, **attributes) -> ParseTreeNode:
    node = ParseTreeNode(symbol, token)
    node.attributes.update(attributes)
    return node
