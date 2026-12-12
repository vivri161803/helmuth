import difflib
import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser

from helmuth.pipeline.quote_check import locate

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


class _BlockParser(HTMLParser):
    BLOCKS = {"p", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []
        self.depth = 0
        self.current: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.BLOCKS:
            self._flush()
            self.depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in self.BLOCKS:
            self._flush()
            self.depth = max(0, self.depth - 1)

    def handle_data(self, data: str) -> None:
        self.current.append(data)

    def _flush(self) -> None:
        text = " ".join("".join(self.current).split())
        if text:
            self.blocks.append(text)
        self.current = []


def storage_blocks(storage_html: str) -> list[str]:
    parser = _BlockParser()
    parser.feed(storage_html)
    parser.close()
    parser._flush()
    return parser.blocks


def added_blocks(previous: list[str], current: list[str]) -> list[str]:
    matcher = difflib.SequenceMatcher(a=previous, b=current, autojunk=False)
    added: list[str] = []
    for tag, _, _, start, end in matcher.get_opcodes():
        if tag in ("insert", "replace"):
            added.extend(current[start:end])
    return added


EDITABLE_BLOCKS = ("p", "li", "td")


@dataclass(frozen=True)
class StorageBlock:
    tag: str
    start: int
    inner_start: int
    inner_end: int
    end: int
    text: str
    has_markup: bool


class _SpanParser(HTMLParser):
    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=False)
        self.source = source
        self.line_starts = [0]
        for index, char in enumerate(source):
            if char == "\n":
                self.line_starts.append(index + 1)
        self.open: list[tuple[str, int, int, list[str]]] = []
        self.blocks: list[StorageBlock] = []

    def _offset(self) -> int:
        line, column = self.getpos()
        return self.line_starts[line - 1] + column

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in EDITABLE_BLOCKS:
            start = self._offset()
            opening = self.get_starttag_text() or ""
            self.open.append((tag, start, start + len(opening), []))

    def handle_endtag(self, tag: str) -> None:
        if tag not in EDITABLE_BLOCKS:
            return
        if not any(frame[0] == tag for frame in self.open):
            return
        inner_end = self._offset()
        end = self.source.index(">", inner_end) + 1
        while self.open:
            name, start, inner_start, parts = self.open.pop()
            if name == tag:
                text = " ".join("".join(parts).split())
                markup = "<" in self.source[inner_start:inner_end]
                self.blocks.append(
                    StorageBlock(tag, start, inner_start, inner_end, end, text, markup)
                )
                return

    def handle_data(self, data: str) -> None:
        for frame in self.open:
            frame[3].append(data)

    def handle_entityref(self, name: str) -> None:
        self.handle_data(html.unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        self.handle_data(html.unescape(f"&#{name};"))


def editable_blocks(storage_html: str) -> list[StorageBlock]:
    parser = _SpanParser(storage_html)
    parser.feed(storage_html)
    parser.close()
    return parser.blocks


def find_block(storage_html: str, quote: str) -> StorageBlock | None:
    found = [block for block in editable_blocks(storage_html) if locate(quote, block.text)]
    if not found:
        return None
    return min(found, key=lambda block: block.end - block.start)


def replace_block(storage_html: str, block: StorageBlock, text: str) -> str:
    return (
        storage_html[: block.inner_start]
        + html.escape(text, quote=False)
        + storage_html[block.inner_end :]
    )


def insert_after_block(storage_html: str, block: StorageBlock, text: str) -> str:
    paragraph = f"<p>{html.escape(text, quote=False)}</p>"
    if block.tag == "p":
        return storage_html[: block.end] + paragraph + storage_html[block.end :]
    return storage_html[: block.inner_end] + paragraph + storage_html[block.inner_end :]


def word_diff(old: str, new: str) -> list[dict[str, str]]:
    before = old.split()
    after = new.split()
    matcher = difflib.SequenceMatcher(a=before, b=after, autojunk=False)
    lines: list[dict[str, str]] = []
    for tag, a_start, a_end, b_start, b_end in matcher.get_opcodes():
        if tag == "equal":
            lines.append({"op": "equal", "text": " ".join(before[a_start:a_end])})
            continue
        if a_end > a_start:
            lines.append({"op": "delete", "text": " ".join(before[a_start:a_end])})
        if b_end > b_start:
            lines.append({"op": "insert", "text": " ".join(after[b_start:b_end])})
    return lines
