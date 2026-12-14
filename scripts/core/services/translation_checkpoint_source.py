"""Recompute adapter checkpoint identity from source files, never from saved results."""
from pathlib import Path


def checkpoint_source_hash(recovery):
    root = Path(recovery["source_root"])
    config = recovery.get("configuration_snapshot") or {}
    policy = config.get("batch_policy") or {}
    probably_stolen = str(policy.get("version", "")).startswith("probably-stolen-")
    # Both native CSV and prepared companions use the adapter's resource hash.
    # Older managed jobs predate the game-specific configuration policy.
    managed = (root / ".remis-managed-bindings.json").is_file() and (root / "manifest.xml").is_file()
    if probably_stolen or managed:
        from scripts.core.game_adapters.workflow_bridge import discover_files
        from scripts.core.services.source_snapshot_service import SourceFileInput, SourceSnapshotService
        files = discover_files(str(root), {"id": "probably_stolen"},
                               {"code": config.get("source_lang_code", "en")})
        if not files:
            raise ValueError("Probably Stolen source resources are missing")
        inputs = [SourceFileInput(relative_path=f["file_path"], path=f["path"]) for f in files]
        return SourceSnapshotService().build_snapshot(inputs).source_snapshot_hash
    return recovery["source_snapshot_hash"]
