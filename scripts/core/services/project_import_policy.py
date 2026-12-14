"""Source ownership checks for project import."""

from pathlib import Path

from scripts.core.game_adapters.project_support import inspect_support


class ExternalProjectReferenceError(ValueError):
    """A reference import would write Remis metadata to an external source."""


def resolve_project_import_paths(
    game_id: str, import_mode: str, source_path: str, managed_root: str,
) -> tuple[str, str]:
    if game_id != "probably_stolen":
        return source_path, managed_root
    source = Path(source_path).resolve()
    root = Path(managed_root).resolve()
    if import_mode == "reference" and not source.is_relative_to(root):
        raise ExternalProjectReferenceError(
            "Use copy mode to import a Probably Stolen mod outside Remis's source directory."
        )
    return str(source), str(root)


class ProjectSourceBlockedError(ValueError):
    def __init__(self, diagnostics: list[dict]):
        super().__init__("Resolve the Probably Stolen source errors before importing.")
        self.diagnostics = diagnostics


def project_import_blockers(support: dict) -> list[dict]:
    if support.get("game_id") != "probably_stolen":
        return []
    return [diagnostic for diagnostic in support["diagnostics"] if diagnostic.get("severity") == "error"]


def check_project_import_source(
    game_id: str, source_path: str, source_language: str, game_version: str | None,
) -> None:
    if game_id == "probably_stolen":
        blockers = project_import_blockers(inspect_support(game_id, source_path, source_language, game_version))
        if blockers:
            raise ProjectSourceBlockedError(blockers)
