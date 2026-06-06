from __future__ import annotations


def error(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}
