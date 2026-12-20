def _annotation_text(node):
    details = []
    if getattr(node, "data_type", None):
        details.append(f"type={node.data_type}")
    entry = getattr(node, "symbol_entry", None)
    if entry is not None:
        details.append(f"symbol={entry.name}:{entry.kind}")
    for key, value in getattr(node, "attributes", {}).items():
        if not str(key).startswith("_"):
            details.append(f"{key}={value}")
    if not details:
        return ""
    return " [" + ", ".join(str(part) for part in details) + "]"


def format_tree(node, indent=0, show_annotations=True):
    if node is None:
        return ""
    prefix = "  " * indent
    leaf = f" '{node.token.lexeme}'" if node.token is not None else ""
    annotations = _annotation_text(node) if show_annotations else ""
    lines = [prefix + node.symbol + leaf + annotations]
    for child in node.children:
        lines.append(format_tree(child, indent + 1, show_annotations))
    return "\n".join(line for line in lines if line != "")


def print_tree(node, indent=0):
    text = format_tree(node, indent)
    if text:
        print(text)


def format_symbol_table(symbol_table):
    return symbol_table.dump()


def print_symbol_table(symbol_table):
    print(format_symbol_table(symbol_table))
