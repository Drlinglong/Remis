"""Bounded, read-only discovery. A DLL is evidence of unknown coverage, not no text."""
from pathlib import Path
import stat
import re
import xml.etree.ElementTree as ET

from .contracts import Diagnostic, Discovery, Resource


def _safe(root: Path, path: Path) -> bool:
    current = path
    while True:
        attributes = getattr(current.lstat(), "st_file_attributes", 0)
        if current.is_symlink() or attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
            return False
        if current == root:
            break
        if current.parent == current:
            return False
        current = current.parent
    return path.resolve().is_relative_to(root.resolve())


def discover_native(root: Path, locale: str, game_version: str | None) -> Discovery:
    root = Path(root).absolute()
    diagnostics, resources = [], []
    metadata = {"game_version": game_version, "steam_app_id": "4348910",
                "coverage_scope": "native_csv_only", "runtime_verified": False,
                "delivery_mode": "independent_translation_mod"}
    try:
        if not locale:
            raise ValueError("Unsupported source locale; no implicit English fallback")
        manifest = root / "manifest.xml"
        if not _safe(root, manifest) or manifest.stat().st_size > 256 * 1024:
            raise ValueError("Unsafe or oversized manifest")
        text = manifest.read_text(encoding="utf-8-sig")
        if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
            raise ValueError("Manifest entities are unsupported")
        xml = ET.fromstring(text)
        mod_id = (xml.findtext("ID") or "").strip()
        if xml.tag != "Manifest" or not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}", mod_id):
            raise ValueError("Select one Mod root containing Manifest/ID")
        metadata["source_mod_id"] = mod_id
        from scripts.core.services.probably_stolen_preparation import BINDINGS
        binding = root / BINDINGS
        binding_metadata = {}
        if binding.exists():
            if not _safe(root, binding) or binding.stat().st_size > 16 * 1024 * 1024:
                raise ValueError("Unsafe managed binding file")
            import hashlib
            binding_metadata["managed_bindings_sha256"] = hashlib.sha256(binding.read_bytes()).hexdigest()
            metadata["managed_text_prepared"] = True
            metadata["coverage_scope"] = "selected_managed_text_only"
        path = root / "Localization" / f"{locale}.csv"
        if path.exists():
            if not _safe(root, path):
                raise ValueError("Locale links outside the selected Mod are unsupported")
            resources.append(Resource(path, path.relative_to(root).as_posix(), {"source_mod_id": mod_id, **binding_metadata}))
        else:
            diagnostics.append(Diagnostic("native_locale_missing", f"No Localization/{locale}.csv; this does not establish absence of text", str(root), "error"))
        assemblies = xml.findall("./Assemblies/Assembly")
        if assemblies:
            diagnostics.append(Diagnostic("assembly_text_unresolved", "DLL text needs /api/agent/probably-stolen/managed/inspect and reviewed preparation; native CSV inspection does not cover it", str(manifest)))
        external = root / "translations.json"
        if external.exists() or any("EnglishTranslation" in (item.text or "") for item in assemblies):
            diagnostics.append(Diagnostic("external_translation_hook_review", "Third-party translations.json is not native CSV. Verify its keys/text/templates schema, runtime path, merge order and locale activation; the observed English patch is inactive for Chinese locales", str(root)))
    except (OSError, ValueError, ET.ParseError) as exc:
        diagnostics.append(Diagnostic("native_mod_invalid", str(exc), str(root), "error"))
    return Discovery(tuple(resources), tuple(diagnostics), metadata)
