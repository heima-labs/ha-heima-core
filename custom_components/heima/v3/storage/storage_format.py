"""Pre-schema storage format admission for the V3 SQLite file."""

from collections.abc import Collection
from sqlite3 import Connection

V3_STORAGE_FORMAT = 2


class StorageFormatRefused(ValueError):
    """Existing Heima tables carry a different storage format."""

    def __init__(self, found: int, expected: int) -> None:
        self.found = found
        self.expected = expected
        super().__init__(f"Heima V3 storage format {found}; expected {expected}")


def check_storage_format(
    connection: Connection, required_tables: Collection[str]
) -> StorageFormatRefused | None:
    """Read only the format and table names before schema preparation."""
    found = int(connection.execute("PRAGMA user_version").fetchone()[0])
    present = {
        row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")
    }
    if present.intersection(required_tables) and found != V3_STORAGE_FORMAT:
        return StorageFormatRefused(found, V3_STORAGE_FORMAT)
    return None
