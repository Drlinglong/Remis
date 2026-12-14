"""Probably Stolen native localization; never load or rewrite Mod assemblies."""
from __future__ import annotations

from pathlib import Path

from .contracts import Diagnostic, Discovery, Document, Entry, Resource
from .probably_stolen_discovery import discover_native
from .probably_stolen_syntax import validate as validate_syntax

LOCALES = {"en": "en", "zh-CN": "zh", "fr": "fr", "de": "de", "es": "es",
           "ja": "ja", "pl": "pl", "ru": "ru"}


class ProbablyStolenAdapter:
    id = game_id = "probably_stolen"

    def language_folder(self, language: dict) -> str:
        # Capability projection asks about all catalog languages, including unsupported ones.
        return LOCALES.get(language.get("code", ""), "")

    def discover(self, root: Path, source_lang: dict, game_version: str | None = None) -> Discovery:
        return discover_native(root, self.language_folder(source_lang), game_version)

    def parse(self, path: Path, metadata: dict | None = None) -> Document:
        if path.stat().st_size > 8 * 1024 * 1024:
            raise ValueError("Native locale exceeds the 8 MiB inspection limit")
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return self.parse_text(handle.read(), path, metadata)

    def parse_text(self, text: str, path: Path, metadata: dict | None = None) -> Document:
        entries, diagnostics, seen = [], [], set()
        for number, line in enumerate(text.lstrip("\ufeff").splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, comma, raw = line.partition(",")
            key, value = key.strip(), raw.strip()
            if not comma or not key or key in seen:
                diagnostics.append(Diagnostic("invalid_csv_entry", f"Missing separator/key or duplicate key at line {number}", str(path), "error").as_dict())
                continue
            if value.startswith('"') != value.endswith('"'):
                diagnostics.append(Diagnostic("physical_multiline_or_quote", f"Unbalanced quoted value at line {number}", str(path), "error").as_dict())
                continue
            if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
                value = value[1:-1].replace('""', '"')
            seen.add(key)
            entries.append(Entry(key, value, number))
        if not entries:
            diagnostics.append(Diagnostic("native_csv_empty", "No native localization entries", str(path), "error").as_dict())
        return Document(path, text, tuple(entries), {**(metadata or {}), "diagnostics": diagnostics})

    def render(self, document: Document, translations: dict[str, str], target_lang: dict) -> dict[str, str]:
        locale = self.language_folder(target_lang)
        if not locale:
            raise ValueError("Unsupported Probably Stolen locale")
        if document.metadata.get("diagnostics"):
            raise ValueError("Resolve native CSV parse errors before rendering")
        lines = document.source_text.lstrip("\ufeff").splitlines(keepends=True)
        for entry in document.entries:
            value = translations.get(entry.key, entry.value)
            if "\n" in value or "\r" in value:
                raise ValueError("Use literal \\n; physical multiline values are unsupported")
            if self.validate(entry.value, value):
                raise ValueError(f"Protected tokens changed for {entry.key}")
            old = lines[entry.line_number - 1]
            ending = "\r\n" if old.endswith("\r\n") else "\n" if old.endswith("\n") else ""
            prefix = old.partition(",")[0]
            lines[entry.line_number - 1] = prefix + ',"' + value.replace('"', '""') + '"' + ending
        return {f"Localization/{locale}.csv": "".join(lines)}

    def package_metadata(self, root: Path, target_lang: dict, game_version: str | None = None) -> dict[str, str]:
        metadata = {"REMIS-INSTALL.txt": (
            "Managed translation working files. Export an independent translation Mod through the Agent package API.\n"
            "Enable the exported companion alongside its original Mod; do not modify the original folder.\n"
            "No source assets or assemblies included. Runtime behavior requires in-game verification.\n"
        )}
        from scripts.core.services.probably_stolen_preparation import BINDINGS
        binding_path = root / BINDINGS
        if binding_path.is_file():
            metadata["remis-bindings.json"] = binding_path.read_text(encoding="utf-8")
        return metadata

    def validate(self, source: str, target: str) -> list[Diagnostic]:
        return validate_syntax(source, target)
