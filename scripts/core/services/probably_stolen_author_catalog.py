"""Reviewed CyberElectronics dictionary integration, separate from generic CLR scanning."""
from copy import deepcopy
import hashlib


def apply_author_catalog(scan: dict, bindings: dict) -> dict:
    if scan["source_mod_id"] != "CyberElectronics":
        raise ValueError("This author catalog profile is specific to CyberElectronics")
    result = deepcopy(bindings)
    name = "ProbablyStolenEnglishTranslationPatch.dll"
    original = next(a for a in scan["assemblies"] if a["file"] == name)
    target = next(a for a in result["assemblies"] if a["file"] == name)
    methods = {m["name"]: m["token"] for m in original["methods"]
               if m["type"] == "EnglishTranslationMod.TranslationCatalog"}
    target["catalog_reload_token"] = methods["Load"]
    target["catalog_locale_guard_token"] = methods["get_ShouldTranslate"]
    for assembly in result["assemblies"]:
        for entry in assembly["entries"]:
            location = entry["location"]
            pointer = location.get("pointer", [])
            if assembly["file"] == name and location["kind"] == "resource_json" and len(pointer) == 2:
                if pointer[0] in {"text", "templates"}:
                    entry["expected"] = entry["source"]
                    entry["source"] = pointer[1]
                elif pointer[0] == "keys":
                    entry["source_language"] = "en"  # Twelve author-provided English key labels.
                else:
                    raise ValueError("Select only text/templates/keys dictionary entries")
            entry["candidate_id"] = entry["id"]
            # Same source text across embedded tables gets one consistent translation.
            entry["id"] = "text_" + hashlib.sha256(entry["source"].encode("utf-8")).hexdigest()[:24]
    result["author_catalog_profile"] = "cyber-electronics-translation-catalog-v1"
    return result
