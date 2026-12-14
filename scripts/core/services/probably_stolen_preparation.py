"""Persist reviewed CLR candidates as normal managed translation source, not a DLL copy."""
import json
import uuid
from pathlib import Path
import xml.etree.ElementTree as ET

from scripts.core.services.probably_stolen_managed_scan import inspect_mod, fingerprint

BINDINGS = ".remis-managed-bindings.json"


def storage() -> Path:
    from scripts.app_settings import APP_DATA_DIR
    root = Path(APP_DATA_DIR) / "probably-stolen-managed"
    root.mkdir(parents=True, exist_ok=True)
    return root


def scan_source(root: Path) -> dict:
    scan = inspect_mod(root)
    scan_id = uuid.uuid4().hex
    scan["scan_id"] = scan_id
    (storage() / (scan_id + ".json")).write_text(json.dumps(scan, ensure_ascii=False), encoding="utf-8")
    return scan


def read_scan(scan_id: str) -> dict:
    if len(scan_id) != 32 or any(c not in "0123456789abcdef" for c in scan_id):
        raise ValueError("Invalid scan ID")
    return json.loads((storage() / (scan_id + ".json")).read_text(encoding="utf-8"))


def verify_scan(scan: dict):
    from scripts.core.game_adapters.probably_stolen_discovery import _safe
    root = Path(scan["source_path"])
    for relative, digest in [("manifest.xml", scan["manifest_sha256"]),
                             *((a["file"], a["sha256"]) for a in scan["assemblies"])]:
        path = root / relative
        if not _safe(root, path) or fingerprint(path) != digest:
            raise ValueError("Source changed after inspection; rescan before preparation")


def build_bindings(scan: dict, selected: list[str], static_roots: list[dict]) -> dict:
    entries = {e["id"]: e for a in scan["assemblies"] for e in a["entries"]}
    if not selected or len(selected) != len(set(selected)) or any(key not in entries for key in selected):
        raise ValueError("Select a nonempty, unique list of inspected candidate IDs")
    if any(entries[key]["status"] == "excluded" for key in selected):
        raise ValueError("Structural identifiers and excluded entries cannot be prepared")
    if any(entries[key].get("runtime_hook_supported") is False for key in selected):
        raise ValueError("Selected IL text requires an unsupported generic/static-constructor hook")
    selected_set = set(selected)
    has_resources = any(entries[key]["location"]["kind"] == "resource_json" for key in selected)
    assemblies = []
    for assembly in scan["assemblies"]:
        chosen = [e for e in assembly["entries"] if e["id"] in selected_set]
        roots = [r for r in static_roots if r.get("assembly") == assembly["file"]]
        allowed = {r["field_token"] for r in assembly["static_roots"]}
        if any(r.get("field_token") not in allowed for r in roots):
            raise ValueError("Unknown static field root")
        readers = [r for r in assembly["resource_readers"] if r.get("runtime_hook_supported", True)] if has_resources else []
        if not chosen and not roots and not readers:
            continue
        assemblies.append({"file": assembly["file"], "sha256": assembly["sha256"],
            "mvid": assembly["mvid"], "name": assembly["assembly_name"], "entries": chosen,
            "resource_readers": readers, "resources": assembly["resources"],
            "static_roots": roots})
    if any(r.get("assembly") not in {a["file"] for a in assemblies} for r in static_roots):
        raise ValueError("Unknown static root assembly")
    return {"schema_version": 1, "source_mod_id": scan["source_mod_id"], "assemblies": assemblies,
            "unselected_count": scan["entry_count"] - len(selected), "runtime_verified": False}


async def prepare_project(scan: dict, bindings: dict, name: str, source_language: str, manager) -> dict:
    from scripts.core.game_adapters.probably_stolen import LOCALES
    if source_language not in LOCALES:
        raise ValueError("Unsupported source language")
    verify_scan(scan)
    root = storage() / ("prepared-" + uuid.uuid4().hex)
    (root / "Localization").mkdir(parents=True)
    xml = ET.Element("Manifest")
    ET.SubElement(xml, "ID").text = scan["source_mod_id"]
    ET.SubElement(xml, "Name").text = name
    ET.SubElement(xml, "Capabilities")
    (root / "manifest.xml").write_text(ET.tostring(xml, encoding="unicode"), encoding="utf-8")
    entries = list({e["id"]: e for a in bindings["assemblies"] for e in a["entries"]}.values())
    lines = []
    for entry in entries:
        value = entry["source"].replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")
        lines.append(entry["id"] + ',"' + value.replace('"', '""') + '"')
    (root / "Localization" / (LOCALES[source_language] + ".csv")).write_text("\n".join(lines) + "\n", encoding="utf-8")
    serialized = json.dumps(bindings, ensure_ascii=False, indent=2)
    if len(serialized.encode("utf-8")) > 16 * 1024 * 1024:
        raise ValueError("Selected bindings exceed the runtime size limit")
    (root / BINDINGS).write_text(serialized, encoding="utf-8", newline="")
    project = await manager.create_project(name=name, folder_path=str(root), game_id="probably_stolen",
                                          source_language=source_language, import_mode="copy", game_version=None)
    return {"project": project, "selected_entry_count": len(entries),
            "unselected_count": bindings["unselected_count"], "runtime_verified": False,
            "delivery_mode": "independent_translation_mod", "source_modified": False}


def scan_summary(scan: dict, offset: int = 0, limit: int = 100, *, view: str = "entries",
                 assembly: str | None = None, status: str | None = None) -> dict:
    entries = [{**e, "assembly": a["file"]} for a in scan["assemblies"] if not assembly or a["file"] == assembly
               for e in a[view] if not status or e.get("status") == status]
    details = []
    for item in scan["assemblies"]:
        metadata = {k: v for k, v in item.items() if k not in {"entries", "methods", "static_roots", "resource_readers", "diagnostics"}}
        metadata.update(diagnostics=item.get("diagnostics", [])[:20], diagnostics_count=len(item.get("diagnostics", [])))
        metadata.update({key + "_count": len(item[key]) for key in ("entries", "static_roots", "resource_readers")})
        details.append(metadata)
    return {key: value for key, value in scan.items() if key != "assemblies"} | {
        "assemblies": details, "view": view, "filtered_count": len(entries),
        "entries": entries[offset:offset + limit], "offset": offset,
        "next_offset": offset + limit if offset + limit < len(entries) else None,
        "allowed_actions": ["review_candidates", "plan_managed_preparation"]}
