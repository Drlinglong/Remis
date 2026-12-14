"""Combine validated language outputs into one independent companion, without staging copies."""
import hashlib
import json
import uuid
import zipfile
from pathlib import Path

from .probably_stolen_export import inspect_overlay
from .probably_stolen_companion import runtime_payload, manifest_text, package_identity


def inspect_multilingual(roots: list[Path], binding_override: bytes | None = None) -> dict:
    previews = [inspect_overlay(root) for root in roots]
    if not previews or len({p["source_mod_id"] for p in previews}) != 1 or len({p["managed_text"] for p in previews}) != 1:
        raise ValueError("Select language outputs from the same original Mod and runtime mode")
    files = [f for p in previews for f in p["files"]]
    if len(files) != len(set(files)):
        raise ValueError("Duplicate language outputs")
    managed = previews[0]["managed_text"]
    if binding_override is not None:
        if not managed:
            raise ValueError("Binding refresh requires managed translation outputs")
        from .probably_stolen_binding_refresh import validate_identical_sources
        validate_identical_sources(roots, binding_override)
    if managed and len({hashlib.sha256((root / "remis-bindings.json").read_bytes()).hexdigest() for root in roots}) != 1:
        raise ValueError("Languages have different managed source bindings")
    result = dict(previews[0])
    result.update(files=sorted(files), mod_id=package_identity(result["source_mod_id"], files, managed),
                  fingerprint=hashlib.sha256(json.dumps(previews, sort_keys=True).encode("utf-8")).hexdigest(),
                  package_files=sorted(set(f for p in previews for f in p["package_files"])),
                  language_count=len(files), multilingual=True)
    if binding_override is not None:
        digest = hashlib.sha256(binding_override).hexdigest()
        result.update(bindings_refreshed=True, bindings_sha256=digest,
                      fingerprint=hashlib.sha256((result["fingerprint"] + digest).encode("ascii")).hexdigest())
    return result


def export_multilingual(roots: list[Path], export_root: Path, fingerprint: str, binding_override: bytes | None = None) -> dict:
    from .agent_game_output_service import _path_has_reparse
    current = inspect_multilingual(roots, binding_override)
    if current["fingerprint"] != fingerprint:
        raise ValueError("Output changed after multilingual preview")
    if export_root.exists() and _path_has_reparse(export_root.parent, Path(export_root.name)):
        raise ValueError("Linked export directory")
    export_root.mkdir(parents=True, exist_ok=True)
    target = export_root / ("probably-stolen-" + uuid.uuid4().hex + ".zip")
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        prefix = current["mod_id"] + "/"
        for root in roots:
            for relative in inspect_overlay(root)["files"]:
                archive.write(root / relative, prefix + relative)
        binary, _ = runtime_payload(current["managed_text"])
        archive.writestr(prefix + current["runtime_binary"], binary)
        archive.writestr(prefix + "manifest.xml", manifest_text(current["source_mod_id"], current["mod_id"], current["managed_text"]).encode("utf-8"))
        if current["managed_text"]:
            if binding_override is not None:
                archive.writestr(prefix + "remis-bindings.json", binding_override)
            else:
                archive.write(roots[0] / "remis-bindings.json", prefix + "remis-bindings.json")
        archive.writestr(prefix + "remis-export.json", json.dumps(current, ensure_ascii=False, indent=2).encode("utf-8"))
        archive.writestr(prefix + "REMIS-INSTALL.txt", b"Enable this companion AND the original Mod. Select one of the included game languages. Restart after changing Mods. In-game acceptance is pending.\n")
    return {**current, "output_path": str(target), "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "status": "completed", "deployed": False, "allowed_actions": ["inspect_export", "plan_install"]}
