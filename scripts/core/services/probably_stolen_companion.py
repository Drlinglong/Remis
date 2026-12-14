"""Package our own native runtime bridge, never the original author's assemblies."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

BINARY = "Remis.ProbablyStolen.Translation.dll"


def runtime_payload(managed: bool = False) -> tuple[bytes, dict]:
    from scripts.app_settings import DATA_DIR
    root = Path(DATA_DIR) / "probably_stolen_companion"
    if managed:
        root = root / "managed"
    receipt = json.loads((root / "build.json").read_text(encoding="utf-8"))
    binary = (root / ("Remis.ProbablyStolen.Managed.dll" if managed else BINARY)).read_bytes()
    if hashlib.sha256(binary).hexdigest() != receipt["binary_sha256"]:
        raise ValueError("Remis companion runtime checksum mismatch")
    return binary, receipt


def package_identity(source_mod_id: str, files: list[str], managed: bool = False) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}", source_mod_id):
        raise ValueError("Original Mod has an invalid native ID")
    identity = source_mod_id + "\n" + "\n".join(sorted(files))
    if managed:
        identity += "\nmanaged"
    return "remis.translation." + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]


def manifest_text(source_mod_id: str, mod_id: str, managed: bool = False) -> str:
    root = ET.Element("Manifest")
    for key, value in {"ID": mod_id, "Name": f"Remis translation for {source_mod_id}",
                       "Author": "Remis user", "ModVersion": "1.0.0",
                       "Description": "Enable alongside the original Mod. Selected text translation; no original assets. Restart the game after changing enabled Mods."}.items():
        ET.SubElement(root, key).text = value
    ET.SubElement(root, "GameVersions")
    ET.SubElement(ET.SubElement(root, "Prerequisites"), "Mod").text = source_mod_id
    ET.SubElement(ET.SubElement(root, "Assemblies"), "Assembly").text = "Remis.ProbablyStolen.Managed.dll" if managed else BINARY
    capabilities = ET.SubElement(root, "Capabilities")
    if managed:
        for value in ("files", "reflection-external", "dynamic-code"):
            ET.SubElement(capabilities, "Capability").text = value
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"
