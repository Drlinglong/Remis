"""Conservative reuse of explicit on-disk translations within one Mod."""
import json
from pathlib import Path

from .registry import resource_adapter


def existing_translations(
    file_data: dict, target_lang: dict, *, origins: dict[int, str] | None = None,
) -> dict[int, str]:
    key_map = file_data.get("key_map", {})
    first = next(iter(key_map.values()), {}) if isinstance(key_map, dict) else {}
    document = first.get("adapter_document")
    adapter = resource_adapter(first.get("adapter_id"))
    if not document or not adapter:
        return {}
    source_root = Path(document.metadata.get("source_root", document.path.parent))
    roots = [source_root]
    config_path = Path(document.metadata.get("project_root", source_root)) / ".remis_project.json"
    # Probably Stolen jobs can leave source fallbacks in registered output folders.
    # A folder registration is not evidence of an accepted translation. Reuse only
    # original native locale files here; managed results use validated checkpoints.
    if adapter.id != "probably_stolen" and config_path.is_file():
        from scripts.app_settings import resolve_path
        config = json.loads(config_path.read_text(encoding="utf-8")).get("config", {})
        roots.extend(Path(resolve_path(path)) for path in config.get("translation_dirs", []))
    expected = adapter.render(document, {e.key: e.value for e in document.entries}, target_lang)
    folder = adapter.language_folder(target_lang).casefold()
    candidates = {}
    for root in roots:
        for relative in expected:
            name = Path(relative).name
            for path in root.rglob(name) if root.is_dir() else ():
                if folder not in [part.casefold() for part in path.parts] and not (adapter.id == "probably_stolen" and path.stem.casefold() == folder):
                    continue
                if path.resolve() == document.path.resolve() or not path.resolve().is_relative_to(root.resolve()):
                    continue
                try:
                    target = adapter.parse(path)
                except (OSError, ValueError):
                    continue
                for entry in target.entries:
                    if entry.value.strip():
                        candidates.setdefault(entry.key, set()).add(entry.value)
    ambiguous = [entry.key for entry in document.entries if len(candidates.get(entry.key, set())) > 1]
    if ambiguous:
        raise ValueError("Conflicting existing translations require review: " + ", ".join(ambiguous))
    result = {index: next(iter(candidates[entry.key])) for index, entry in enumerate(document.entries)
              if len(candidates.get(entry.key, set())) == 1}
    if origins is not None:
        origins.update((index, "existing_target") for index in result)
    if adapter.id == "probably_stolen":
        from scripts.core.services.probably_stolen_reuse import load_matches
        for index, value in load_matches(source_root, document, target_lang["code"]).items():
            if index in result and result[index] != value:
                raise ValueError("Reviewed and native translations conflict")
            if origins is not None:
                origins[index] = "reviewed_and_existing_target" if index in result else "reviewed"
            result[index] = value
    return result
