"""Refresh approved source-version bindings only when every captured source is identical."""
import json
from pathlib import Path

from scripts.core.game_adapters.workflow_bridge import MANIFEST
from .agent_game_output_service import _path_has_reparse


async def read_project_bindings(project_id, manager, source_directory):
    project = await manager.get_project(project_id)
    if not project or project.get("game_id") != "probably_stolen":
        raise ValueError("Binding refresh requires a prepared Probably Stolen project")
    root = Path(project["source_path"])
    base = Path(source_directory).resolve()
    if not root.is_absolute() or ".." in root.parts or not root.is_relative_to(base):
        raise ValueError("Binding source project is outside managed source storage")
    path = root / ".remis-managed-bindings.json"
    if _path_has_reparse(base, path.relative_to(base)) or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Binding refresh requires an unlinked, bounded prepared binding file")
    return path.read_bytes()


def validate_identical_sources(roots, payload):
    binding = json.loads(payload.decode("utf-8"))
    if binding.get("schema_version") != 1:
        raise ValueError("Unsupported refreshed binding schema")
    normalized = lambda text: text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")
    entries = [entry for assembly in binding["assemblies"] for entry in assembly["entries"]]
    sources = {entry["id"]: normalized(entry["source"]) for entry in entries}
    if not sources or any(sources[entry["id"]] != normalized(entry["source"]) for entry in entries):
        raise ValueError("Conflicting refreshed source bindings")
    for root in roots:
        manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
        old = json.loads((root / "remis-bindings.json").read_text(encoding="utf-8"))
        captured = {entry["key"]: entry["source"] for record in manifest["files"].values() for entry in record["entries"]}
        if (binding.get("source_mod_id") != manifest["source_mod_id"]
                or binding.get("author_catalog_profile") != old.get("author_catalog_profile") or sources != captured):
            raise ValueError("Binding refresh requires identical source IDs, text, Mod and catalog profile")
