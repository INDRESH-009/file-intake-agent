from __future__ import annotations

import zipfile

from app.config.settings import (
    MAX_ARCHIVE_ENTRIES,
    MAX_ARCHIVE_MEMBER_BYTES,
    MAX_ARCHIVE_UNCOMPRESSED_BYTES,
)


class UnsafeArchiveError(Exception):
    """Raised when an archive exceeds configured inspection limits."""


class EncryptedArchiveError(Exception):
    """Raised when an archive contains encrypted members."""


def validate_archive(archive: zipfile.ZipFile) -> None:
    members = archive.infolist()
    if len(members) > MAX_ARCHIVE_ENTRIES:
        raise UnsafeArchiveError("Archive contains too many entries.")

    total_size = 0
    for member in members:
        if member.flag_bits & 0x1:
            raise EncryptedArchiveError("Archive is encrypted.")
        if member.file_size > MAX_ARCHIVE_MEMBER_BYTES:
            raise UnsafeArchiveError(f"Archive member {member.filename!r} is too large.")
        total_size += member.file_size
        if total_size > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
            raise UnsafeArchiveError("Archive expands beyond the configured size limit.")


def read_member(archive: zipfile.ZipFile, name: str) -> bytes:
    member = archive.getinfo(name)
    if member.file_size > MAX_ARCHIVE_MEMBER_BYTES:
        raise UnsafeArchiveError(f"Archive member {name!r} is too large.")
    return archive.read(member)
