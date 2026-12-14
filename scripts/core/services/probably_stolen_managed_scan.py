"""Static CLR inspection: never import, load or execute community assemblies."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

TEXT_FIELDS = frozenset({"name", "description", "flavor", "text", "title", "label", "dialogue",
                         "dialog", "message", "tooltip", "displayname", "caption", "question", "answer"})
IDENTIFIER_FIELDS = frozenset({"id", "key", "type", "group", "path", "icon", "sprite", "asset", "resource", "condition"})
MAX_DLL = 64 * 1024 * 1024
MAX_TEXT = 16384


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def candidate_id(assembly: str, location: dict, value: str) -> str:
    raw = json.dumps([assembly, location, value], sort_keys=True, ensure_ascii=False)
    return "entry_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def classify(value: str, field: str = "", *, il: bool = False) -> tuple[str, str]:
    if not value.strip() or len(value) > MAX_TEXT:
        return "excluded", "empty_or_oversized"
    if field.casefold() in IDENTIFIER_FIELDS:
        return "excluded", "structural_identifier"
    if field.casefold() in TEXT_FIELDS:
        return "recommended", "known_text_field"
    if il:
        return "review", "literal_may_affect_logic_or_logging"
    return "review", "unknown_text_field"


def json_strings(value, pointer: tuple[str, ...] = (), depth: int = 0):
    if depth > 40:
        raise ValueError("JSON nesting exceeds inspection limit")
    if isinstance(value, str):
        yield pointer, value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield from json_strings(child, (*pointer, key), depth + 1)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from json_strings(child, (*pointer, str(index)), depth + 1)


def _entry(assembly, location, value, field="", il=False):
    status, reason = classify(value, field, il=il)
    return {"id": candidate_id(assembly, location, value), "assembly": assembly,
            "location": location, "source": value, "status": status, "reason": reason}


def _resources(pe, assembly, diagnostics):
    entries, resources = [], []
    asset_count = 0
    for resource in pe.net.resources:
        name, data = str(resource.name), resource.data
        if name.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".ogg", ".wav", ".mp3", ".ttf", ".otf")):
            asset_count += 1
            continue
        if not isinstance(data, bytes) or not name.lower().endswith((".json", ".txt", ".csv", ".xml")):
            diagnostics.append({"code": "resource_format_unhandled", "resource": name})
            continue
        if len(data) > 8 * 1024 * 1024:
            diagnostics.append({"code": "resource_too_large", "resource": name})
            continue
        resources.append({"name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        try:
            text = data.decode("utf-8-sig")
            if name.lower().endswith(".json"):
                for pointer, value in json_strings(json.loads(text)):
                    entries.append(_entry(assembly, {"kind": "resource_json", "resource": name,
                        "pointer": list(pointer)}, value, pointer[-1] if pointer else ""))
                    if len(entries) > 100000:
                        raise ValueError("Resource string candidate limit reached; scan is partial")
            else:
                # Keep unsupported serializers visible; never flatten arbitrary XML/CSV into prose.
                diagnostics.append({"code": "resource_serializer_review", "resource": name,
                                    "message": "Text resource found; JSON/IL runtime adapter cannot safely rewrite this format"})
        except (UnicodeError, ValueError, RecursionError) as exc:
            diagnostics.append({"code": "resource_parse_error", "resource": name, "message": str(exc)})
    if asset_count:
        diagnostics.append({"code": "non_text_assets_not_scanned", "count": asset_count})
    return entries, resources


def _methods(pe, assembly, diagnostics):
    from dncil.cil.body.reader import read_method_body_from_bytes
    entries, roots, methods, readers = [], [], [], []
    generic_table = pe.net.mdtables.GenericParam
    generic_owners = {(r.Owner.table.name, r.Owner.row_index) for r in generic_table.rows} if generic_table else set()
    for type_index, typ in enumerate(pe.net.mdtables.TypeDef, 1):
        type_name = str(typ.TypeNamespace) + "." + str(typ.TypeName)
        for field in typ.FieldList:
            if field.row.Flags.fdStatic and not field.row.Flags.fdLiteral:
                roots.append({"type": type_name.strip("."), "field_token": 0x04000000 | field.row_index,
                              "field": str(field.row.Name)})
        for index in typ.MethodList:
            method = index.row
            if not method.Rva:
                continue
            try:
                body = read_method_body_from_bytes(pe.get_data(method.Rva, 1024 * 1024))
                method_token = 0x06000000 | index.row_index
                ordinal = 0
                reads_resource = False
                hookable = str(method.Name) != ".cctor" and ("TypeDef", type_index) not in generic_owners and ("MethodDef", index.row_index) not in generic_owners
                for instruction in body.instructions:
                    if instruction.opcode.name in {"call", "callvirt"}:
                        token = getattr(instruction.operand, "value", 0)
                        if token >> 24 == 0x0A:
                            member = pe.net.mdtables.MemberRef.rows[(token & 0xFFFFFF) - 1]
                            if str(member.Name) == "GetManifestResourceStream":
                                owner = member.Class.row
                                reads_resource = reads_resource or str(getattr(owner, "TypeName", "")) == "Assembly"
                    if instruction.opcode.name != "ldstr":
                        continue
                    token = instruction.operand.value
                    value = pe.net.user_strings.get(token & 0xFFFFFF).value
                    location = {"kind": "il_string", "method_token": method_token,
                                "type": type_name.strip("."), "method": str(method.Name),
                                "ordinal": ordinal, "il_offset": instruction.offset - body.header_size}
                    entries.append({**_entry(assembly, location, value, il=True), "runtime_hook_supported": hookable})
                    ordinal += 1
                if reads_resource:
                    readers.append({"method_token": method_token, "type": type_name.strip("."), "method": str(method.Name), "runtime_hook_supported": hookable})
                if ordinal:
                    methods.append({"token": method_token, "type": type_name.strip("."), "name": str(method.Name)})
            except Exception as exc:
                diagnostics.append({"code": "method_scan_failed", "type": type_name,
                                    "method": str(method.Name), "message": type(exc).__name__})
            if len(entries) > 100000:
                raise ValueError("Assembly has too many string candidates")
    return entries, roots, methods, readers


def inspect_assembly(path: Path) -> dict:
    import dnfile
    if path.stat().st_size > MAX_DLL:
        raise ValueError("Assembly exceeds 64 MiB static inspection limit")
    content = path.read_bytes()
    if len(content) > MAX_DLL:
        raise ValueError("Assembly exceeds 64 MiB static inspection limit")
    pe = dnfile.dnPE(data=content)
    try:
        if not pe.net or not pe.net.mdtables or not pe.net.mdtables.Assembly:
            raise ValueError("Not a managed .NET assembly; native/IL2CPP needs another adapter")
        diagnostics = []
        entries, resources = _resources(pe, path.name, diagnostics)
        literals, roots, methods, readers = _methods(pe, path.name, diagnostics)
        return {"file": path.name, "sha256": hashlib.sha256(content).hexdigest(),
                "assembly_name": str(pe.net.mdtables.Assembly.rows[0].Name),
                "mvid": str(pe.net.mdtables.Module.rows[0].Mvid), "resources": resources,
                "entries": entries + literals, "static_roots": roots, "methods": methods, "resource_readers": readers,
                "diagnostics": diagnostics}
    finally:
        pe.close()


def inspect_mod(root: Path) -> dict:
    import xml.etree.ElementTree as ET
    from pefile import PEFormatError
    from scripts.core.game_adapters.probably_stolen_discovery import _safe
    manifest = root / "manifest.xml"
    if not _safe(root, manifest) or manifest.stat().st_size > 256 * 1024:
        raise ValueError("Unsafe or oversized manifest")
    text = manifest.read_text(encoding="utf-8-sig")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("Manifest entities are unsupported")
    try:
        xml = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("Invalid Mod manifest XML") from exc
    mod_id = (xml.findtext("ID") or "").strip()
    if xml.tag != "Manifest" or not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}", mod_id):
        raise ValueError("Invalid native Mod ID")
    assemblies, diagnostics = [], []
    names = list(dict.fromkeys((item.text or "").strip() for item in xml.findall("./Assemblies/Assembly")))
    if len(names) > 32:
        raise ValueError("Select a Mod with at most 32 declared assemblies")
    total = 0
    for name in names:
        path = root / name
        if Path(name).name != name or not name.lower().endswith(".dll") or not _safe(root, path):
            raise ValueError("Assembly must be an unlinked DLL directly inside the Mod root")
        total += path.stat().st_size
        if total > 256 * 1024 * 1024:
            raise ValueError("Declared assemblies exceed 256 MiB scan limit")
        try:
            assemblies.append(inspect_assembly(path))
        except (ValueError, OSError, PEFormatError) as exc:
            diagnostics.append({"code": "assembly_scan_failed", "file": name, "message": str(exc)})
    entries = [entry for assembly in assemblies for entry in assembly["entries"]]
    return {"source_path": str(root), "source_mod_id": mod_id, "manifest_sha256": fingerprint(manifest),
            "assemblies": assemblies, "diagnostics": diagnostics, "entry_count": len(entries),
            "counts": {state: sum(e["status"] == state for e in entries) for state in ("recommended", "review", "excluded")},
            "executes_mod_code": False, "runtime_verified": False,
            "coverage": "declared_managed_assemblies_json_resources_and_il_literals"}
