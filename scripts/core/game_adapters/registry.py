"""Explicit adapter registration, independent of providers and user state."""
from pathlib import Path

from .contracts import GameAdapter

ADAPTER_FACTORIES = {
    "probably_stolen": ("probably_stolen", "ProbablyStolenAdapter"),
    "project_zomboid": ("project_zomboid", "ProjectZomboidAdapter"),
    "rimworld": ("rimworld", "RimWorldAdapter"),
}


def resource_adapter(profile: dict | str | None) -> GameAdapter | None:
    """Return a structured resource adapter, preserving legacy workflow defaults."""
    game_id = profile if isinstance(profile, str) else (profile or {}).get("id", "")
    factory = ADAPTER_FACTORIES.get(game_id)
    if not factory:
        return None
    from importlib import import_module
    module, name = factory
    return getattr(import_module(f"{__package__}.{module}"), name)()


def get_adapter(profile: dict) -> GameAdapter:
    adapter = resource_adapter(profile)
    if adapter:
        return adapter
    from .legacy import LegacyAdapter
    return LegacyAdapter(profile)


def adapter_for_path(path: str | Path) -> GameAdapter | None:
    """Recognize only game resource directories; generic JSON remains interchange."""
    candidate = Path(path)
    parts = [part.casefold() for part in candidate.parts]
    suffix = candidate.suffix.casefold()
    if candidate.parent.name.casefold() == "localization" and suffix == ".csv" and _native_csv_context(candidate):
        return resource_adapter("probably_stolen")
    if "translate" in parts and suffix in {".txt", ".json"}:
        return resource_adapter("project_zomboid")
    if suffix in {".xml", ".txt"}:
        if "languages" in parts and any(p in parts for p in ("keyed", "definjected", "strings")):
            return resource_adapter("rimworld")
        if "defs" in parts and suffix == ".xml":
            return resource_adapter("rimworld")
    return None


def game_capabilities(game_id: str) -> dict:
    structured = game_id in ADAPTER_FACTORIES
    csv = game_id == "surviving_mars"
    return {
        "resource_adapter": game_id if structured else ("surviving_mars_csv" if csv else "paradox"),
        "independent_translation_mod": structured or csv,
        "paradox_deployment": not (structured or csv),
        "source_cleanup": not (structured or csv),
        "runtime_verified": False if structured or csv else None,
        "coverage_kind": "recognized_resources" if structured else "localization_files",
    }


def _native_csv_context(path: Path) -> bool:
    root = path.parent.parent
    if (root / "manifest.xml").is_file():
        return True
    import json
    try:
        return json.loads((root / ".remis-localization-manifest.json").read_text(encoding="utf-8")).get("game_id") == "probably_stolen"
    except (OSError, ValueError, AttributeError):
        return False
