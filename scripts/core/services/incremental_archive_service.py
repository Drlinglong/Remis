import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from scripts.core.archive_manager import archive_manager
from scripts.core.archive_result_persistence import ArchivePersistenceError
from scripts.core.archive_shell_identity import verified_shell_entries
from scripts.core.repositories.archive_identity_lookup import project_archive_identity


class IncrementalArchiveService:
    def __init__(self, am=None):
        self.archive_manager = am or archive_manager

    def check_missing_baseline(self, project_id: str, project_name: str) -> None:
        """Neither a read-only preview nor a resumed job may silently adopt a named archive."""
        linked, exact, conflict = project_archive_identity(self.archive_manager, project_id, project_name)
        if linked or not exact:
            return
        if conflict:
            raise ValueError("The same-name archive belongs to another project. Verify the project ID.")
        raise ValueError(
            "A same-name archive is not linked to this project. Verify ownership, then select the "
            "project again in Incremental Translation or use /baseline/associate before retrying."
        )

    def get_language_entries(self, project_id: str, language_code: str, *, shell_config=None) -> List[Dict[str, Any]]:
        entries = (
            verified_shell_entries(self.archive_manager, project_id, shell_config)
            if language_code == "custom"
            else self.archive_manager.get_entries(project_id=project_id, language=language_code)
        )
        if language_code == "custom" and not any((entry.get("translation") or "").strip() for entry in entries):
            raise ValueError("Shell incremental updates require an existing custom-language baseline")
        return entries

    def get_language_baseline(self, project_id: str, language_code: str) -> Optional[Dict[str, Any]]:
        return self.archive_manager.get_latest_version(project_id=project_id, language=language_code)

    def get_language_entries_and_baseline(
        self, *, project_id: str, language_code: str, shell_config=None, project_name: str = "",
    ) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
        if language_code == "custom":
            entries = self.get_language_entries(
                project_id=project_id, language_code=language_code, shell_config=shell_config,
            )
            return entries, self.get_language_baseline(project_id=project_id, language_code=language_code)
        entries, baseline = self.archive_manager.get_entries_and_baseline(project_id=project_id, language=language_code)
        if not baseline and project_name:
            self.check_missing_baseline(project_id, project_name)
        return entries, baseline

    def archive_language_result(
        self,
        project_id: str,
        project_name: str,
        target_lang_code: str,
        archive_files_data: List[Dict[str, Any]],
        archive_results: Dict[str, List[str]],
        *, shell_config=None,
    ) -> int:
        mod_id = self.archive_manager.resolve_mod_entry(project_name, remote_file_id=project_id)
        if not mod_id:
            raise ArchivePersistenceError("Could not resolve the project's archive identity")

        options = {"shell_config": shell_config} if shell_config is not None else {}
        version_id = self.archive_manager.create_source_version(mod_id, archive_files_data, **options)
        if not version_id:
            raise ArchivePersistenceError("Could not save the incremental source snapshot")

        self.archive_manager.archive_translated_results(
            version_id,
            archive_results,
            archive_files_data,
            target_lang_code,
            **({"shell_config": shell_config} if target_lang_code == "custom" else {}),
        )
        return version_id

    def archive_before_empty_output_failure(self, project_id, project_name, target_lang, build_result, warnings):
        """Keep non-shell translations when every localization write failed."""
        if target_lang["code"] == "custom" or build_result["written_files"] or not build_result.get("warnings"):
            return
        if self.archive_built_output(project_id, project_name, target_lang, build_result, warnings) is None:
            raise ArchivePersistenceError("No localization files were written; translation archive is unavailable")

    def archive_built_output(self, project_id, project_name, target_lang, build_result, warnings):
        language_code = target_lang["code"]
        try:
            version = self.archive_language_result(
                project_id=project_id,
                project_name=project_name,
                target_lang_code=language_code,
                archive_files_data=build_result["archive_files_data"],
                archive_results=build_result["archive_results"],
                **({"shell_config": target_lang} if language_code == "custom" else {}),
            )
        except (ArchivePersistenceError, sqlite3.Error) as exc:
            if language_code != "custom":
                raise ArchivePersistenceError("Could not update the incremental archive baseline") from exc
            warnings.append({
                "code": "incremental_archive_write_failed",
                "target_lang": language_code,
                "message": "Saved shell output, but could not update its archive baseline.",
            })
            return None
        return version
