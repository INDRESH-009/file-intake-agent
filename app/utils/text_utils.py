from __future__ import annotations


def printable_ratio(text: str) -> float:
    if not text:
        return 1.0
    printable = sum(character.isprintable() or character in "\r\n\t" for character in text)
    return printable / len(text)
