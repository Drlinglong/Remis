"""Snapshot and replace only a verified Remis companion, retaining a rollback copy."""
import hashlib
import json
import uuid
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .agent_game_output_service import _path_has_reparse


def installed_snapshot(target: Path, mod_id: str, source_mod_id: str) -> str:
    if _path_has_reparse(target.parent, Path(target.name)) or not target.is_dir():
        raise ValueError("Installed companion must be an unlinked directory")
    files = []
    total = 0
    for path in target.rglob("*"):
        relative = path.relative_to(target)
        if _path_has_reparse(target, relative):
            raise ValueError("Installed companion contains a link")
        if path.is_file():
            total += path.stat().st_size
            if total > 64 * 1024 * 1024:
                raise ValueError("Installed companion exceeds size bound")
            files.append((relative.as_posix(), hashlib.sha256(path.read_bytes()).hexdigest()))
    metadata = json.loads((target / "remis-export.json").read_text(encoding="utf-8"))
    manifest = ET.parse(target / "manifest.xml").getroot()
    if (manifest.findtext("ID") != mod_id or metadata["source_mod_id"] != source_mod_id
            or {name for name, _digest in files} != set(metadata["package_files"])):
        raise ValueError("Existing directory is not the matching declared companion")
    if dict(files).get(metadata["runtime_binary"]) != metadata["runtime_sha256"]:
        raise ValueError("Installed runtime checksum mismatch")
    return hashlib.sha256(json.dumps(sorted(files), separators=(",", ":")).encode("utf-8")).hexdigest()


def write_package(target: Path, preview: dict):
    target.mkdir()
    with zipfile.ZipFile(preview["export_path"]) as archive:
        for relative in preview["files"]:
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            content = archive.read(preview["mod_id"] + "/" + relative)
            with path.open("xb") as handle:
                handle.write(content)
            if path.read_bytes() != content:
                raise ValueError("Installed file verification failed")


def deploy_package(preview: dict) -> dict:
    target = Path(preview["destination"])
    expected = preview.get("existing_tree_sha256")
    if expected is None:
        write_package(target, preview)
        return {"updated": False, "backup_directory": None}
    # Staging and rollback stay on the same volume and outside the game's Mods scanner.
    base = target.parent.parent / ".remis-language-updates"
    base.mkdir(exist_ok=True)
    if _path_has_reparse(target.parent.parent, Path(base.name)):
        raise ValueError("Linked staging directory is unsupported")
    staging = base / uuid.uuid4().hex
    staging.mkdir()
    fresh, backup = staging / "new", staging / "previous"
    write_package(fresh, preview)
    installed_snapshot(fresh, preview["mod_id"], preview["source_mod_id"])
    if installed_snapshot(target, preview["mod_id"], preview["source_mod_id"]) != expected:
        raise ValueError("Installed companion changed since approved preview")
    target.rename(backup)
    try:
        fresh.rename(target)
    except OSError:
        backup.rename(target)
        raise
    return {"updated": True, "backup_directory": str(backup), "previous_tree_sha256": expected}
