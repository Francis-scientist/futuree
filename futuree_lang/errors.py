"""Shared error helpers used by each stage of the compiler."""


class FutureeError(Exception):
    """An error that can be shown directly to a Futuree programmer."""


def location_message(message: str, line: int, column: int) -> str:
    """Add a source location to an error message."""

    return f"{message} (line {line}, column {column})"
