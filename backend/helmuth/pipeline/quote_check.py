QUOTE_EQUIVALENTS = {
    "‘": "'",
    "’": "'",
    "‚": "'",
    "‛": "'",
    "“": '"',
    "”": '"',
    "„": '"',
    "«": '"',
    "»": '"',
}


def _normalize(text: str) -> tuple[str, list[int]]:
    characters: list[str] = []
    positions: list[int] = []
    previous_space = True
    for index, character in enumerate(text):
        if character.isspace():
            if previous_space:
                continue
            characters.append(" ")
            positions.append(index)
            previous_space = True
            continue
        characters.append(QUOTE_EQUIVALENTS.get(character, character))
        positions.append(index)
        previous_space = False
    while characters and characters[-1] == " ":
        characters.pop()
        positions.pop()
    return "".join(characters), positions


def locate(quote: str, chunk: str) -> tuple[int, int] | None:
    needle, _ = _normalize(quote)
    if not needle:
        return None
    haystack, positions = _normalize(chunk)
    found = haystack.find(needle)
    if found < 0:
        return None
    return positions[found], positions[found + len(needle) - 1] + 1
