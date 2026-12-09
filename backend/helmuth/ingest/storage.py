import html
import re

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def text_to_storage(text: str) -> str:
    blocks: list[str] = []
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            blocks.append(f"<p>{html.escape(' '.join(paragraph))}</p>")
            paragraph.clear()

    for raw in text.splitlines():
        line = raw.strip()
        heading = HEADING.match(line)
        if heading:
            flush()
            level = len(heading.group(1))
            blocks.append(f"<h{level}>{html.escape(heading.group(2).strip())}</h{level}>")
        elif not line:
            flush()
        else:
            paragraph.append(line)
    flush()
    return "\n".join(blocks)
