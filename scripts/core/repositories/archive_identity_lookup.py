"""Exact archive identity lookup without the legacy fuzzy-name fallback."""


def exact_archive_id(manager, name):
    if manager.connection is None:
        raise ValueError("Archive database is unavailable")
    row = manager.connection.execute("SELECT mod_id FROM mods WHERE name = ?", (name.strip(),)).fetchone()
    return row["mod_id"] if row else None
