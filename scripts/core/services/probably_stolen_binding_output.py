"""Provenance binding between prepared source, job output and runtime export."""
import hashlib
import json
from pathlib import Path


def validate_binding_output(root: Path, manifest: dict) -> tuple[bool, bytes]:
    expected = manifest.get("managed_bindings_sha256")
    if not expected:
        if (root / "remis-bindings.json").exists():
            raise ValueError("Managed binding file lacks captured provenance")
        return False, b""
    from scripts.core.services.agent_game_output_service import _path_has_reparse
    path = root / "remis-bindings.json"
    if _path_has_reparse(root, Path("remis-bindings.json")) or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Missing, linked or oversized managed binding file")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError("Managed bindings changed after source capture")
    binding = json.loads(content.decode("utf-8"))
    if binding.get("source_mod_id") != manifest["source_mod_id"] or binding.get("schema_version") != 1:
        raise ValueError("Managed binding identity mismatch")
    sources = {entry["key"]: entry["source"] for record in manifest["files"].values() for entry in record["entries"]}
    selected = {e["id"]: e["source"].replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")
                for a in binding["assemblies"] for e in a["entries"]}
    if sources != selected:
        raise ValueError("Managed binding entries do not match captured translation source")
    return True, content
