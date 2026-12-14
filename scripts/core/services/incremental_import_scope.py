"""Select native CSV source and its binding metadata for project source advancement."""
from pathlib import Path

from .incremental_source_paths import checked_source_path


def incremental_import_scope(source_root, game_profile, legacy_scope):
    if (game_profile or {}).get("id") != "probably_stolen":
        return legacy_scope(str(source_root), game_profile)
    root = Path(source_root)
    localization = checked_source_path(root, root / "Localization")
    if not localization.is_dir():
        raise ValueError("Probably Stolen incremental source needs its native Localization directory")
    # Validate nested paths before the managed-copy step can remove any old source items.
    for path in localization.rglob("*"):
        checked_source_path(root, path)
    items = [localization]
    for name in ("manifest.xml", ".remis-managed-bindings.json"):
        path = checked_source_path(root, root / name, missing_ok=True)
        if path.is_file():
            items.append(path)
    return items
