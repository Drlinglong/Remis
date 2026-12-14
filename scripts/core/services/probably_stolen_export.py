"""Validate and export only native locale files recorded by a Remis job."""
import hashlib
import json
import uuid
import zipfile
from pathlib import Path

from scripts.core.game_adapters.probably_stolen import ProbablyStolenAdapter, LOCALES
from scripts.core.game_adapters.workflow_bridge import MANIFEST
from scripts.core.services.probably_stolen_companion import BINARY, runtime_payload, package_identity, manifest_text
from scripts.core.services.agent_game_output_service import _path_has_reparse


def inspect_overlay(root: Path) -> dict:
    if _path_has_reparse(root.parent, Path(root.name)):
        raise ValueError("Linked output roots are unsupported")
    if _path_has_reparse(root, Path(MANIFEST)):
        raise ValueError("Linked manifest is unsupported")
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("game_id") != "probably_stolen" or not manifest.get("source_mod_id"):
        raise ValueError("Not a Probably Stolen job output")
    if not isinstance(manifest.get("files"), dict):
        raise ValueError("Invalid output manifest files")
    files, digest = [], hashlib.sha256()
    digest.update(json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    adapter = ProbablyStolenAdapter()
    for relative, record in manifest.get("files", {}).items():
        if not isinstance(record, dict) or not isinstance(record.get("entries"), list):
            raise ValueError("Invalid output manifest entry records")
        allowed = {f"Localization/{locale}.csv" for locale in LOCALES.values()}
        if relative not in allowed or _path_has_reparse(root, Path(relative)):
            raise ValueError("Unrecognized or linked output resource")
        if relative != f"Localization/{LOCALES.get(record.get('language'))}.csv":
            raise ValueError("Output locale differs from the recorded target language")
        document = adapter.parse(root / relative)
        if document.metadata.get("diagnostics"):
            raise ValueError("Output CSV has parse errors")
        if any(not isinstance(entry, dict) or not isinstance(entry.get("source"), str)
               or not isinstance(entry.get("key"), str) for entry in record["entries"]):
            raise ValueError("Invalid source entry provenance")
        expected = {entry["key"]: entry for entry in record["entries"]}
        if len(expected) != len(record["entries"]):
            raise ValueError("Duplicate source entry provenance")
        if not expected or set(expected) != {entry.key for entry in document.entries}:
            raise ValueError("Output keys differ from captured source keys")
        for entry in document.entries:
            source = expected[entry.key]
            if source.get("needs_review") or adapter.validate(source["source"], entry.value):
                raise ValueError("Resolve source-change review and token validation before export")
        digest.update(relative.encode("utf-8"))
        digest.update((root / relative).read_bytes())
        files.append(relative)
    if not files:
        raise ValueError("No recorded native CSV outputs")
    from scripts.core.services.probably_stolen_binding_output import validate_binding_output
    managed, bindings = validate_binding_output(root, manifest)
    digest.update(bindings)
    binary_name = "Remis.ProbablyStolen.Managed.dll" if managed else BINARY
    _, runtime = runtime_payload(managed)
    digest.update(runtime["binary_sha256"].encode("ascii"))
    mod_id = package_identity(manifest["source_mod_id"], files, managed)
    return {"source_mod_id": manifest["source_mod_id"], "mod_id": mod_id, "files": sorted(files),
            "package_files": sorted([*files, binary_name, "manifest.xml", "REMIS-INSTALL.txt", "remis-export.json"] + (["remis-bindings.json"] if managed else [])),
            "managed_text": managed, "runtime_binary": binary_name,
            "runtime_capabilities": runtime.get("capabilities", []),
            "includes_remis_runtime": True,
            "runtime_sha256": runtime["binary_sha256"], "requires_original_mod": True,
            "fingerprint": digest.hexdigest(), "runtime_verified": False,
            "delivery_mode": "independent_translation_mod", "includes_source_assets": False}


def export_overlay(root: Path, export_root: Path, fingerprint: str) -> dict:
    current = inspect_overlay(root)
    if current["fingerprint"] != fingerprint:
        raise ValueError("Output changed after preview; create a new export plan")
    if export_root.exists() and _path_has_reparse(export_root.parent, Path(export_root.name)):
        raise ValueError("Linked export directories are unsupported")
    export_root.mkdir(parents=True, exist_ok=True)
    target = export_root / f"probably-stolen-{uuid.uuid4().hex}.zip"
    try:
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            prefix = current["mod_id"] + "/"
            for relative in current["files"]:
                archive.write(root / relative, prefix + relative)
            binary, runtime = runtime_payload(current["managed_text"])
            if runtime["binary_sha256"] != current["runtime_sha256"]:
                raise ValueError("Companion runtime changed after preview")
            archive.writestr(prefix + current["runtime_binary"], binary)
            if current["managed_text"]:
                archive.write(root / "remis-bindings.json", prefix + "remis-bindings.json")
            archive.writestr(prefix + "manifest.xml", manifest_text(current["source_mod_id"], current["mod_id"], current["managed_text"]).encode("utf-8"))
            instruction = ("Extract this folder into the game's Mods directory. Enable this translation Mod AND its original Mod.\n"
                           "Do not copy Localization into the original Mod. Restart after enabling or disabling Mods.\n"
                           "Only selected bindings are covered. Unselected, skipped hooks or cached text may remain untranslated.\n"
                           "No original Mod DLLs or assets are included. In-game acceptance remains pending.\n")
            archive.writestr(prefix + "REMIS-INSTALL.txt", instruction.encode("utf-8"))
            archive.writestr(prefix + "remis-export.json", json.dumps(current, ensure_ascii=False, indent=2).encode("utf-8"))
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return {**current, "output_path": str(target),
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "status": "completed",
            "allowed_actions": ["inspect_export"], "deployed": False}
