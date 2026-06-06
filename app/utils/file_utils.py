from __future__ import annotations

from pathlib import Path


def normalize_extension(file_path: str | Path) -> str:
    return Path(file_path).suffix.lower()


def safe_file_name(file_path: str | Path) -> str:
    return Path(file_path).name


def read_magic_signature(file_path: str | Path, length: int = 16) -> str:
    with open(file_path, "rb") as file:
        return file.read(length).hex()
