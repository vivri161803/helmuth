from typing import Any


def text_to_adf(text: str) -> dict[str, Any]:
    paragraphs = [block.strip() for block in text.split("\n\n") if block.strip()]
    content = [
        {"type": "paragraph", "content": [{"type": "text", "text": paragraph}]}
        for paragraph in paragraphs
    ]
    return {"type": "doc", "version": 1, "content": content}


def _inline(node: dict[str, Any]) -> str:
    kind = node.get("type")
    if kind == "text":
        return str(node.get("text", ""))
    if kind == "mention":
        attrs = node.get("attrs") or {}
        name = str(attrs.get("text") or "").lstrip("@")
        return f"@{name}" if name else ""
    if kind == "hardBreak":
        return "\n"
    return "".join(_inline(child) for child in node.get("content") or [])


BLOCK_TYPES = {"paragraph", "heading", "codeBlock", "blockquote", "listItem", "tableCell"}


def _blocks(node: dict[str, Any], lines: list[str]) -> None:
    kind = node.get("type")
    children = node.get("content") or []
    if kind in BLOCK_TYPES and all(child.get("type") not in BLOCK_TYPES for child in children):
        line = _inline(node).strip()
        if line:
            lines.append(line)
        return
    if kind == "tableRow":
        cells = [_inline(cell).strip() for cell in children]
        line = " | ".join(cell for cell in cells if cell)
        if line:
            lines.append(line)
        return
    if not children and kind not in BLOCK_TYPES:
        line = _inline(node).strip()
        if line:
            lines.append(line)
        return
    for child in children:
        _blocks(child, lines)


def adf_to_text(doc: dict[str, Any] | None) -> str:
    if not doc:
        return ""
    lines: list[str] = []
    _blocks(doc, lines)
    return "\n".join(lines)
