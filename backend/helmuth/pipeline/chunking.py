import re
from dataclasses import dataclass
from html.parser import HTMLParser

SECTION_SEPARATOR = " > "
MARKDOWN_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
BLOCK_TAGS = {"p", "li", "tr", "pre", "blockquote", "div", "br", "td", "th"}


@dataclass(frozen=True)
class Chunk:
    section_path: str
    text: str


class _Sections:
    def __init__(self, document_title: str) -> None:
        self.document_title = document_title
        self.headings: list[tuple[int, str]] = []
        self.lines: list[str] = []
        self.chunks: list[Chunk] = []

    def path(self) -> str:
        titles = [title for _, title in self.headings] or [self.document_title]
        return SECTION_SEPARATOR.join(title for title in titles if title)

    def flush(self) -> None:
        text = "\n".join(line.strip() for line in self.lines).strip()
        text = re.sub(r"\n{3,}", "\n\n", text)
        if text:
            self.chunks.append(Chunk(section_path=self.path(), text=text))
        self.lines = []

    def heading(self, level: int, title: str) -> None:
        self.flush()
        self.headings = [(lvl, name) for lvl, name in self.headings if lvl < level]
        self.headings.append((level, title.strip()))


def chunk_markdown(text: str, document_title: str) -> list[Chunk]:
    sections = _Sections(document_title)
    in_code = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
        match = None if in_code else MARKDOWN_HEADING.match(line)
        if match:
            sections.heading(len(match.group(1)), match.group(2))
        else:
            sections.lines.append(line)
    sections.flush()
    return sections.chunks


class _StorageParser(HTMLParser):
    def __init__(self, sections: _Sections) -> None:
        super().__init__(convert_charrefs=True)
        self.sections = sections
        self.heading_level: int | None = None
        self.heading_text: list[str] = []
        self.current: list[str] = []

    def _end_block(self) -> None:
        line = "".join(self.current).strip()
        if line:
            self.sections.lines.append(line)
        self.current = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HEADING_TAGS:
            self._end_block()
            self.heading_level = HEADING_TAGS[tag]
            self.heading_text = []
        elif tag in BLOCK_TAGS:
            self._end_block()

    def handle_endtag(self, tag: str) -> None:
        if tag in HEADING_TAGS and self.heading_level is not None:
            self.sections.heading(self.heading_level, "".join(self.heading_text))
            self.heading_level = None
        elif tag in BLOCK_TAGS:
            self._end_block()

    def handle_data(self, data: str) -> None:
        if self.heading_level is not None:
            self.heading_text.append(data)
        else:
            self.current.append(data)

    def finish(self) -> None:
        self._end_block()
        self.sections.flush()


def chunk_storage_html(html: str, document_title: str) -> list[Chunk]:
    sections = _Sections(document_title)
    parser = _StorageParser(sections)
    parser.feed(html)
    parser.close()
    parser.finish()
    return sections.chunks
