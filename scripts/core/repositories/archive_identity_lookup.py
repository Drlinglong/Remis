"""Exact archive identity lookup without the legacy fuzzy-name fallback."""
from scripts.core.archive_operation import archive_operation


def has_project_owner(cursor, mod_id):
    """Legacy local_<folder> aliases are not project identities."""
    return cursor.execute(
        "SELECT 1 FROM mod_identities WHERE mod_id = ? AND substr(remote_file_id, 1, 6) != 'local_' LIMIT 1",
        (mod_id,),
    ).fetchone() is not None


@archive_operation
def project_archive_identity(manager, project_id, name):
    """Inspect ownership without the GUI's automatic legacy association."""
    if manager.connection is None:
        raise ValueError("Archive database is unavailable")
    linked = manager.get_mod_id_by_remote_id(project_id)
    row = manager.connection.execute("SELECT mod_id FROM mods WHERE name = ?", (name.strip(),)).fetchone()
    exact = row["mod_id"] if row else None
    conflict = bool(exact and (linked != exact if linked else has_project_owner(manager.connection, exact)))
    return linked, exact, conflict
