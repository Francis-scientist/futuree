"""Turn Futuree source characters into a stream of tokens."""

from dataclasses import dataclass
import re

from .errors import FutureeError, location_message


@dataclass(frozen=True)
class Token:
    """One meaningful piece of source code, with its original location."""

    kind: str
    value: object
    line: int
    column: int


_HEADER_LINE = re.compile(r"^\s*code(?:\s+\")?\s*$")


def _remove_program_markers(source: str) -> str:
    """Remove the optional standalone ``code \"`` and closing quote lines.

    The quote marker is only accepted on its own header/footer line. Quotes
    inside statements are still ordinary string delimiters.
    """

    lines = source.splitlines(keepends=True)
    first_content = next(
        (index for index, line in enumerate(lines) if line.strip()), None
    )
    if first_content is None:
        return source

    first = lines[first_content].rstrip("\r\n")
    if not _HEADER_LINE.fullmatch(first):
        return source

    # Keep the newline so token locations later in the file stay accurate.
    lines[first_content] = "\n" if lines[first_content].endswith("\n") else ""
    last_content = next(
        (index for index in range(len(lines) - 1, -1, -1) if lines[index].strip()),
        None,
    )
    if last_content is not None and lines[last_content].strip() == '"':
        lines[last_content] = (
            "\n" if lines[last_content].endswith("\n") else ""
        )
    return "".join(lines)


def tokenize(source: str) -> list[Token]:
    """Convert source text into tokens, reporting malformed text early."""

    source = _remove_program_markers(source)
    tokens: list[Token] = []
    index = 0
    line = 1
    column = 1

    def advance() -> str:
        nonlocal index, line, column
        char = source[index]
        index += 1
        if char == "\n":
            line += 1
            column = 1
        else:
            column += 1
        return char

    while index < len(source):
        char = source[index]
        if char.isspace():
            advance()
            continue

        start_line, start_column = line, column
        if char.isalpha() or char == "_":
            start = index
            while index < len(source) and (
                source[index].isalnum() or source[index] == "_"
            ):
                advance()
            tokens.append(
                Token("IDENTIFIER", source[start:index], start_line, start_column)
            )
            continue

        if char.isdigit() or (
            char == "." and index + 1 < len(source) and source[index + 1].isdigit()
        ):
            start = index
            saw_dot = False
            while index < len(source):
                current = source[index]
                if current.isdigit():
                    advance()
                elif current == "." and not saw_dot:
                    saw_dot = True
                    advance()
                else:
                    break
            spelling = source[start:index]
            value = float(spelling) if saw_dot else int(spelling)
            tokens.append(
                Token("NUMBER", value, start_line, start_column)
            )
            continue

        if char == '"':
            advance()
            pieces: list[str] = []
            while index < len(source) and source[index] != '"':
                current = advance()
                if current == "\\":
                    if index >= len(source):
                        raise FutureeError(
                            location_message(
                                "String ends after an escape character",
                                start_line,
                                start_column,
                            )
                        )
                    escaped = advance()
                    escape_map = {
                        '"': '"',
                        "\\": "\\",
                        "n": "\n",
                        "t": "\t",
                    }
                    if escaped not in escape_map:
                        raise FutureeError(
                            location_message(
                                f"Unsupported string escape \\{escaped}",
                                line,
                                max(1, column - 2),
                            )
                        )
                    pieces.append(escape_map[escaped])
                else:
                    pieces.append(current)
            if index >= len(source):
                raise FutureeError(
                    location_message("Unclosed string", start_line, start_column)
                )
            advance()  # closing quote
            tokens.append(Token("STRING", "".join(pieces), start_line, start_column))
            continue

        single_character_tokens = {
            "+": "PLUS",
            "-": "MINUS",
            "*": "STAR",
            "/": "SLASH",
            "(": "LEFT_PAREN",
            ")": "RIGHT_PAREN",
            ",": "COMMA",
            ":": "COLON",
            "=": "EQUALS",
            "@": "AT",
            "%": "PERCENT",
        }
        if char in single_character_tokens:
            advance()
            tokens.append(
                Token(single_character_tokens[char], char, start_line, start_column)
            )
            continue

        raise FutureeError(
            location_message(f"Unexpected character {char!r}", line, column)
        )

    tokens.append(Token("EOF", None, line, column))
    return tokens
