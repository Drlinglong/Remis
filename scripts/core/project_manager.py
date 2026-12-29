import sqlite3
import os
import shutil
import uuid
import re
import json
import datetime
import logging
import asyncio
from typing import List, Optional, Dict, Any, Callable, TYPE_CHECKING
from dataclasses import dataclass
from pathlib import Path
from scripts.app_settings import PROJECTS_DB_PATH, SOURCE_DIR, GAME_ID_ALIASES, GAME_PROFILES_BY_ID, resolve_path

if TYPE_CHECKING:
    from scripts.schemas.project import IncrementalUpdateRequest

# Configure logger
logger = logging.getLogger(__name__)
from scripts.core.project_json_manager import ProjectJsonManager
from scripts.core.services.kanban_service import KanbanService
from scripts.core.services.project_manifest_scope import discover_project_files
from scripts.core.services.project_import_policy import check_project_import_source, resolve_project_import_paths
from scripts.core.services.translation_archive_service import TranslationArchiveService
from scripts.core.services.project_version_context import (
    project_sidecar_context,
    read_project_sidecar,
)
from scripts.utils.i18n_utils import paradox_to_iso
from scripts.utils.validation_logger import ValidationLogger
from scripts.core.db_models import Project as DBProject, ProjectFile as DBProjectFile, ProjectHistory

# Keep deprecated dataclasses for backward compatibility if imported elsewhere,
# but internally we use DBProject/DBProjectFile Pydantic models.
@dataclass
class Project:
    project_id: str
    name: str
    game_id: str
    source_path: str
    target_path: str
    status: str
    created_at: str
    notes: str = ""

@dataclass
class ProjectFile:
    file_id: str
    project_id: str
    file_path: str
    status: str
    original_key_count: int
    line_count: int = 0
    file_type: str = 'source'

class ProjectManager:
    def __init__(self, file_service=None, project_repository=None, kanban_service=None, archive_service=None, db_path: str = PROJECTS_DB_PATH):
        """
        Args:
            file_service: Injected FileService instance. 
            project_repository: Injected ProjectRepository instance.
            kanban_service: Injected KanbanService instance.
        """
        self.db_path = db_path
        if file_service is None:
            from scripts.core.services.file_service import FileService
            file_service = FileService()
        self.file_service = file_service
        self.repository = project_repository
        self.kanban_service = kanban_service

        # Fallback for KanbanService
        if not self.kanban_service:
            from scripts.core.services.kanban_service import KanbanService
            self.kanban_service = KanbanService(repository=self.repository)
        # Fallback for Repository
        if not self.repository:
            from scripts.core.repositories.project_repository import ProjectRepository
            self.repository = ProjectRepository(db_path)

        if getattr(self.kanban_service, "repository", None) is None:
            self.kanban_service.repository = self.repository

        self.archive_service = archive_service or TranslationArchiveService()
    def _normalize_source_root_path(self, folder_path: str, game_id: str) -> str:
        normalized_game_id = GAME_ID_ALIASES.get(game_id.lower(), game_id)
        game_profile = GAME_PROFILES_BY_ID.get(normalized_game_id)
        if not game_profile:
            return os.path.abspath(folder_path)

        source_loc_folder = str(game_profile.get("source_localization_folder", "")).lower()
        abs_path = os.path.abspath(folder_path)
        path_obj = Path(abs_path)

        if path_obj.name.lower() == source_loc_folder:
            return str(path_obj.parent)

        if path_obj.parent.name.lower() == source_loc_folder:
            return str(path_obj.parent.parent)

        return abs_path

    def _get_import_scope_items(self, source_root: str, game_profile: Optional[Dict[str, Any]]) -> List[Path]:
        root_path = Path(source_root)
        if not root_path.exists() or (game_profile and game_profile.get("source_localization_folder") == "."):
            return []
        candidate_rel_paths = []
        if game_profile:
            candidate_rel_paths.extend(game_profile.get("protected_items", []) or [])
            source_loc_folder = game_profile.get("source_localization_folder")
            metadata_file = game_profile.get("metadata_file")
            if source_loc_folder:
                candidate_rel_paths.append(source_loc_folder)
            if metadata_file:
                candidate_rel_paths.append(metadata_file)

        candidate_rel_paths.extend([
            "localisation",
            "localization",
            "descriptor.mod",
            ".descriptor.mod",
            "metadata.json",
            ".metadata",
            "thumbnail.png",
        ])

        items = []
        seen = set()
        for rel_path in candidate_rel_paths:
            if not rel_path:
                continue
            candidate = root_path / Path(str(rel_path).replace("\\", os.sep).replace("/", os.sep))
            try:
                resolved = candidate.resolve()
            except OSError:
                resolved = candidate.absolute()
            key = str(resolved).lower()
            if key in seen or not candidate.exists():
                continue
            seen.add(key)
            items.append(candidate)

        return items

    def _copy_project_source_scope(self, source_path: str, target_path: str, game_profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        import_items = self._get_import_scope_items(source_path, game_profile)
        copied_items = []

        if not import_items:
            shutil.copytree(source_path, target_path)
            return {
                "copy_scope": "full",
                "copied_items": ["."],
            }

        os.makedirs(target_path, exist_ok=False)
        source_root = Path(source_path)
        target_root = Path(target_path)

        for item in import_items:
            rel_path = item.relative_to(source_root)
            destination = target_root / rel_path
            if item.is_dir():
                shutil.copytree(item, destination)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, destination)
            copied_items.append(str(rel_path).replace("\\", "/"))

        return {
            "copy_scope": "selected",
            "copied_items": copied_items,
        }

    def _is_inside_source_root(self, folder_path: str, source_root: str) -> bool:
        try:
            return os.path.commonpath([os.path.abspath(folder_path), source_root]) == source_root
        except ValueError:
            return False

    async def create_project(
        self,
        name: str,
        folder_path: str,
        game_id: str,
        source_language: str,
        import_mode: str = "copy",
        game_version: Optional[str] = None,
    ) -> Dict[str, Any]:
        game_id = GAME_ID_ALIASES.get(game_id.lower(), game_id)
        game_profile = GAME_PROFILES_BY_ID.get(game_id)
        import_mode = (import_mode or "copy").lower()
        if import_mode not in {"copy", "reference"}:
            raise ValueError("import_mode must be 'copy' or 'reference'")
        logger.info(
            f"Creating project '{name}' from '{folder_path}' for game '{game_id}' "
            f"(Source: {source_language}, import_mode={import_mode})"
        )

        # 1. Handle Folder Movement/Validation
        abs_folder_path, source_root = resolve_project_import_paths(
            game_id, import_mode, self._normalize_source_root_path(folder_path, game_id), os.path.abspath(SOURCE_DIR)
        )
        check_project_import_source(game_id, abs_folder_path, source_language, game_version)
        final_source_path = abs_folder_path
        import_metadata = {
            "import_mode": import_mode,
            "selected_path": os.path.abspath(folder_path),
            "original_path": abs_folder_path,
            "copy_scope": "referenced",
            "copied_items": [],
        }

        if import_mode == "copy" and not self._is_inside_source_root(abs_folder_path, source_root):
            logger.info(f"Folder {abs_folder_path} is not in {source_root}. Copying selected project source scope...")
            target_dir_name = os.path.basename(abs_folder_path)
            final_source_path = os.path.join(source_root, target_dir_name)
            counter = 1
            base_name = target_dir_name
            while os.path.exists(final_source_path):
                target_dir_name = f"{base_name}_{counter}"
                final_source_path = os.path.join(source_root, target_dir_name)
                counter += 1

            try:
                import_metadata.update(self._copy_project_source_scope(abs_folder_path, final_source_path, game_profile))
                logger.info(f"Copied project source scope to {final_source_path}: {import_metadata}")
            except Exception as e:
                logger.error(f"Failed to copy folder: {e}")
                raise RuntimeError(f"Failed to copy folder to source directory: {e}")
        else:
            logger.info("Using selected folder in place.")

        project_id = str(uuid.uuid4())
        now = datetime.datetime.now().isoformat()
        
        new_project = DBProject(
            project_id=project_id,
            name=name,
            game_id=game_id,
            source_path=final_source_path,
            source_language=source_language,
            status='active',
            created_at=now,
            last_modified=now
        )
        
        saved_project = await self.repository.create_project(new_project)
        
        # Initialize JSON sidecar
        json_manager = ProjectJsonManager(final_source_path)
        json_manager.update_config({"translation_dirs": [], "source_language": source_language,
                                    "project_import": import_metadata, "game_version": game_version})

        # Scan files (Initial Scan)
        await self.refresh_project_files(project_id)

        # Log initial creation history
        await self.log_history_event(
            project_id=project_id,
            action_type="import",
            description="history.project_import_desc",
            metadata={"name": name}
        )
        
        return {**saved_project.model_dump(), **({"game_version": game_version} if game_version else {})}

    async def get_project_by_file_id(self, file_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves project details associated with a specific file ID."""
        project_data = await self.repository.get_project_by_file_id(file_id)
        if project_data:
             try:
                 source_path = project_data.get('source_path')
                 if source_path:
                    json_manager = ProjectJsonManager(source_path)
                    config = json_manager.get_config()
                    project_data['source_language'] = config.get('source_language', 'english')
             except Exception:
                 pass
             return await self._normalize_project_record(project_data)
        return None

    async def _normalize_project_record(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        if not project_data:
            return project_data
        source_path = project_data.get("source_path")
        if source_path:
            project_data.update(project_sidecar_context(source_path, project_data))
        if not project_data or not project_data.get("source_path") or not project_data.get("game_id"):
            return project_data

        normalized_source_path = self._normalize_source_root_path(project_data["source_path"], project_data["game_id"])
        if normalized_source_path != project_data["source_path"]:
            project_data["source_path"] = normalized_source_path
            project_id = project_data.get("project_id")
            if project_id:
                try:
                    await self.repository.update_project_source_path(project_id, normalized_source_path)
                    logger.info(f"Normalized legacy project source_path to mod root: {normalized_source_path}")
                except Exception as exc:
                    logger.error(f"Failed to persist normalized source_path for project {project_id}: {exc}")
        return project_data

    def _discover_project_files(self, project: Dict[str, Any], *, reuse=False) -> Dict[str, Any]:
        sidecar = read_project_sidecar(project["source_path"])
        config = sidecar.get("config", {}) if isinstance(sidecar.get("config"), dict) else {}
        raw_translation_dirs = config.get("translation_dirs", [])
        translation_dirs = [
            resolve_path(path) for path in raw_translation_dirs if isinstance(path, str) and path
        ] if isinstance(raw_translation_dirs, list) else []
        kanban = sidecar.get("kanban", {}) if isinstance(sidecar.get("kanban"), dict) else {}
        tasks = kanban.get("tasks", {}) if isinstance(kanban.get("tasks"), dict) else {}
        status_by_file_id = {
            str(task_id): task["status"]
            for task_id, task in tasks.items()
            if isinstance(task, dict) and isinstance(task.get("status"), str)
        }
        return discover_project_files(
            self, reuse=reuse,
            project_id=project.get("project_id") or project.get("id"),
            source_path=project["source_path"],
            translation_dirs=translation_dirs,
            source_language=project.get("source_language", "en"),
            game_id=project.get("game_id", "victoria3"),
            status_by_file_id=status_by_file_id,
            game_version=config.get("game_version") if isinstance(config.get("game_version"), str) else None,
        )

    async def _get_project_for_discovery(self, project_id: str) -> Optional[Dict[str, Any]]:
        """Read project metadata and normalize paths in memory without persistence."""
        project_record = await self.repository.get_project(project_id)
        if not project_record:
            return None
        project = project_record.model_dump()
        if project.get("source_path") and project.get("game_id"):
            project["source_path"] = self._normalize_source_root_path(
                project["source_path"],
                project["game_id"],
            )
        return project

    async def refresh_project_files(self, project_id: str, *, _reuse=False) -> Dict[str, Any]:
        """Return a fresh, read-only disk manifest for the project."""
        project = await self._get_project_for_discovery(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")
        return self._discover_project_files(project, reuse=_reuse)

    async def repair_project_metadata(self, project_id: str) -> Dict[str, Any]:
        """
        Validates and repairs project-side metadata/cache files, then refreshes the
        project file index. This is intentionally conservative: it preserves
        existing translation directories when possible and only rewrites known
        corrupt/missing sidecars.
        """
        project = await self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        source_path = Path(project["source_path"])
        if not source_path.exists() or not source_path.is_dir():
            raise ValueError(f"Project source path is missing or not a directory: {source_path}")

        actions: List[str] = []
        warnings: List[str] = []

        sidecar_path = source_path / ".remis_project.json"
        sidecar_existed = sidecar_path.exists()
        raw_sidecar: Dict[str, Any] = {}
        if sidecar_existed:
            try:
                raw_sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
                if not isinstance(raw_sidecar, dict):
                    warnings.append(".remis_project.json did not contain an object; rebuilding.")
                    raw_sidecar = {}
            except Exception as exc:
                warnings.append(f".remis_project.json was unreadable; rebuilding. ({exc})")
                raw_sidecar = {}
        else:
            actions.append("created_project_sidecar")

        json_manager = ProjectJsonManager(str(source_path))
        config = json_manager.get_config()
        if not config and isinstance(raw_sidecar.get("config"), dict):
            config = raw_sidecar["config"]
        translation_dirs = config.get("translation_dirs", [])
        if not isinstance(translation_dirs, list):
            warnings.append("translation_dirs was not a list; resetting to an empty list.")
            translation_dirs = []

        normalized_dirs: List[str] = []
        seen_dirs = set()
        missing_translation_dirs: List[str] = []
        for raw_dir in translation_dirs:
            if not isinstance(raw_dir, str) or not raw_dir.strip():
                warnings.append("Dropped an invalid translation directory entry.")
                continue
            resolved_dir = os.path.abspath(raw_dir)
            if resolved_dir in seen_dirs:
                actions.append("deduplicated_translation_dir")
                continue
            seen_dirs.add(resolved_dir)
            normalized_dirs.append(resolved_dir)
            if not Path(resolved_dir).exists():
                missing_translation_dirs.append(resolved_dir)

        if missing_translation_dirs:
            warnings.append(
                f"{len(missing_translation_dirs)} translation director"
                f"{'y is' if len(missing_translation_dirs) == 1 else 'ies are'} missing on disk."
            )

        if not isinstance(raw_sidecar.get("kanban"), dict):
            actions.append("repaired_kanban_metadata")
            raw_sidecar["kanban"] = {
                "columns": ["todo", "in_progress", "proofreading", "paused", "done"],
                "tasks": {},
                "column_order": ["todo", "in_progress", "proofreading", "paused", "done"],
            }

        json_manager.update_config({
            "translation_dirs": normalized_dirs,
            "source_language": project.get("source_language", "en"),
        })
        json_manager.get_kanban_data()

        error_cache_path = source_path / ValidationLogger.FILENAME
        error_cache_status = "missing"
        if error_cache_path.exists():
            try:
                cache_payload = json.loads(error_cache_path.read_text(encoding="utf-8"))
                if isinstance(cache_payload, list):
                    error_cache_status = "valid"
                    stale_entries = [
                        item for item in cache_payload
                        if isinstance(item, dict)
                        and (
                            str(item.get("file_name") or "").replace("\\", "/").startswith("../")
                            or (
                                not item.get("file_path")
                                and item.get("source_context_status") == "missing"
                            )
                        )
                    ]
                    if stale_entries:
                        ValidationLogger.save_errors(str(source_path), [])
                        error_cache_status = "cleared_stale"
                        actions.append("cleared_stale_project_error_cache")
                else:
                    ValidationLogger.save_errors(str(source_path), [])
                    error_cache_status = "rebuilt_empty"
                    actions.append("rebuilt_invalid_error_cache")
            except Exception as exc:
                ValidationLogger.save_errors(str(source_path), [])
                error_cache_status = "rebuilt_empty"
                warnings.append(f".remis_errors.json was unreadable; rebuilt as empty. ({exc})")
                actions.append("rebuilt_invalid_error_cache")

        await self.refresh_project_files(project_id)
        files = await self.get_project_files(project_id)

        return {
            "status": "success",
            "project_id": project_id,
            "source_path": str(source_path),
            "sidecar_path": str(sidecar_path),
            "sidecar_existed": sidecar_existed,
            "translation_dirs": normalized_dirs,
            "missing_translation_dirs": missing_translation_dirs,
            "error_cache_status": error_cache_status,
            "file_count": len(files),
            "actions": actions,
            "warnings": warnings,
        }

    async def get_projects(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns a list of projects, ordered by last_modified."""
        projects = await self.repository.list_projects(status)
        normalized_projects = []
        for project in projects:
            payload = project.model_dump()
            normalized = await self._normalize_project_record(payload)
            normalized_projects.append(normalized)
        return normalized_projects

    async def get_non_active_projects(self) -> List[Dict[str, Any]]:
        """Fetches all projects that are not 'active' (e.g., archived, deleted)."""
        # But repository list_projects filters optionally by status.
        # We need "!= 'active'". Repo might need update or we filter here.
        all_projects = await self.repository.list_projects()
        return [p.model_dump() for p in all_projects if p.status != 'active']

    # --- Project History ---

    async def log_history_event(self, project_id: str, action_type: str, description: str, snapshot_id: Optional[int] = None, metadata: Optional[Dict[str, Any]] = None):
        """Logs a major project event to the history table and updates project summary."""
        await self.repository.add_history_entry(
            project_id=project_id,
            action_type=action_type,
            description=description,
            snapshot_id=snapshot_id,
            extra_metadata=metadata
        )
        logger.info(f"Logged history event '{action_type}' for project {project_id}")

    async def get_project_history(self, project_id: str) -> List[Dict[str, Any]]:
        """Retrieves history for a project as a list of dictionaries."""
        history = await self.repository.get_project_history(project_id)
        return [h.model_dump() for h in history]

    async def delete_history_event(self, history_id: str):
        """Deletes a history event."""
        await self.repository.delete_history_event(history_id)
        logger.info(f"Deleted history event {history_id}")

    # --- Workflows ---
    async def run_incremental_update_workflow(self, config: Any, progress_callback: Optional[Callable] = None, provider_runtime: Any = None):
        """Orchestrates the incremental update workflow."""
        from scripts.workflows.update_translate import run_incremental_update
        from scripts.core.services.game_language_policy import incremental_target_languages
        from scripts.core.services.translation_context_service import context_workflow_kwargs
        from scripts.app_settings import LANGUAGE_BY_CODE, GAME_PROFILES, GAME_PROFILES_BY_ID
        
        project_id = config.project_id
        project = await self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        # Get language and game info
        source_lang_code = project.get("source_language", "en")
        # Handle cases where source_language might be 'english' instead of 'en' 
        # (check paradox_to_iso in utils if needed, but let's assume code for now)
        source_lang_info = LANGUAGE_BY_CODE.get(source_lang_code)
        
        # Fallback for common name mappings if needed
        if not source_lang_info:
             if source_lang_code.lower() == 'english': source_lang_info = LANGUAGE_BY_CODE.get("en")
             else: source_lang_info = LANGUAGE_BY_CODE.get("en") # Ultimate fallback
        game_id = project.get("game_id", "victoria3")
        
        # 1. Try string ID lookup first (e.g. "victoria3")
        game_profile = GAME_PROFILES_BY_ID.get(game_id)
        
        # 2. Fallback to numeric lookup if game_id is actually a number
        if not game_profile:
            game_profile = GAME_PROFILES.get(game_id)

        if not game_profile:
             logger.error(f"Game profile not found for '{game_id}'. Available: {list(GAME_PROFILES_BY_ID.keys())}")
             # Last effort fallback to victoria3
             game_profile = GAME_PROFILES_BY_ID.get("victoria3", {})

        if project.get("game_version"):
            game_profile = {**game_profile, "game_version": project["game_version"]}

        custom_config = getattr(config, "custom_lang_config", None)
        target_lang_infos = incremental_target_languages(
            game_profile, config.target_lang_codes, custom_config.model_dump() if custom_config else None
        )
        result = await run_incremental_update(
            project_id=project_id,
            target_lang_infos=target_lang_infos,
            source_lang_info=source_lang_info,
            game_profile=game_profile,
            selected_provider=config.api_provider,
            model_name=config.model,
            batch_size_limit=config.batch_size_limit,
            source_context_overlap=getattr(config, "source_context_overlap", 0),
            concurrency_limit=config.concurrency_limit,
            rpm_limit=config.rpm_limit,
            dry_run=config.dry_run,
            custom_source_path=config.custom_source_path,
            use_resume=config.use_resume,
            embedded_workshop=config.embedded_workshop.model_dump() if config.embedded_workshop else None,
            reference_reuse=config.reference_reuse.model_dump() if config.reference_reuse else None,
            progress_callback=progress_callback,
            **({"provider_runtime": provider_runtime} if provider_runtime is not None else {}),
            **context_workflow_kwargs(config),
        )
        if (
            result.get("status") == "success"
            and not config.dry_run
            and config.custom_source_path
        ):
            result["source_advancement"] = await self.promote_incremental_source(
                project_id,
                config.custom_source_path,
            )
        return result

    async def check_project_archive(self, project_id: str) -> Dict[str, Any]:
        """Checks if there's valid archival data for this project to perform incremental update."""
        project = await self.get_project(project_id)
        if not project:
            return {"exists": False, "reason": "Project not found"}
        
        project_name = project['name']
        
        latest_version = self.archive_service.archive_manager.get_latest_version(mod_name=project_name, project_id=project_id)
        if not latest_version:
            logging.error(f"[CheckArchive] No archive found for {project_name} (ID: {project_id})")
            return {"exists": False, "reason": "incremental_translation.archive_missing"}
            
        archived_languages = self.archive_service.archive_manager.get_archived_languages(latest_version['id'])
        target_languages = archived_languages or []
        primary_target_language = target_languages[0] if target_languages else None
        source_entry_count = self.archive_service.archive_manager.get_source_entry_count(latest_version['id'])
        source_file_count = self.archive_service.archive_manager.get_source_file_count(latest_version['id'])
        total_translation_entries = self.archive_service.archive_manager.get_total_translated_entry_count(latest_version['id'])
        baseline_versions = []
        for language_code in target_languages:
            baseline = self.archive_service.archive_manager.get_latest_version(
                mod_name=project_name,
                project_id=project_id,
                language=language_code,
            )
            if baseline:
                baseline_versions.append({
                    "language": language_code,
                    "version_id": baseline["id"],
                    "created_at": baseline.get("created_at"),
                    "last_translation_at": baseline.get("last_translation_at"),
                    "translated_count": baseline.get("translated_count"),
                })

        logging.info(f"[CheckArchive] Found archive v{latest_version['id']} for {project_name}. Languages: {target_languages}")

        return {
            "exists": True, 
            "version_id": latest_version['id'], 
            "created_at": latest_version['created_at'],
            "target_language": primary_target_language,
            "target_languages": target_languages,
            "archived_languages": archived_languages,
            "project_name": project_name,
            "baseline_versions": baseline_versions,
            "source_entry_count": source_entry_count,
            "source_file_count": source_file_count,
            "total_translation_entries": total_translation_entries,
            "target_language_count": len(target_languages),
            "last_upload_at": latest_version.get("last_translation_at"),
        }

    async def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        p = await self.repository.get_project(project_id)
        if not p:
            return None
        return await self._normalize_project_record(p.model_dump())

    async def get_project_files(self, project_id: str) -> List[Dict[str, Any]]:
        """Return the current transient disk manifest's file list."""
        manifest = await self.refresh_project_files(project_id, _reuse=True)
        return manifest["files"]

    async def get_dashboard_stats(self) -> Dict[str, Any]:
        """Aggregate dashboard counts from live project manifests, not legacy file rows."""
        project_records = await self.repository.list_projects()
        projects = [record.model_dump() for record in project_records]
        status_counts = {
            "todo": 0,
            "in_progress": 0,
            "proofreading": 0,
            "paused": 0,
            "done": 0,
        }
        game_counts: Dict[str, int] = {}
        for project in projects:
            game_id = str(project.get("game_id") or "unknown")
            game_counts[game_id] = game_counts.get(game_id, 0) + 1
            try:
                files = await self.get_project_files(project["project_id"])
            except (OSError, ValueError) as exc:
                logger.warning(
                    "Skipping unavailable project %s in dashboard file counts: %s",
                    project.get("project_id"),
                    exc,
                )
                continue
            for file_record in files:
                status = file_record.get("status", "todo")
                if status in status_counts:
                    status_counts[status] += 1

        total_files = sum(status_counts.values())
        completed_files = status_counts["done"] + status_counts["proofreading"]
        completion_rate = (
            completed_files / total_files * 100
            if total_files
            else 0
        )
        return {
            "total_projects": len(projects),
            "active_projects": sum(
                1 for project in projects if project.get("status") == "active"
            ),
            "total_files": total_files,
            "status_distribution": [
                {"name": status, "value": count}
                for status, count in status_counts.items()
            ],
            "game_distribution": [
                {"name": game_id, "value": count}
                for game_id, count in sorted(game_counts.items())
            ],
            "total_keys": 0,
            "translated_keys": 0,
            "translated_files": status_counts["done"],
            "completion_rate": round(completion_rate, 1),
        }

    async def get_project_kanban(self, project_id: str) -> Dict[str, Any]:
        """Return a read-only board projection over the current disk manifest."""
        project = await self._get_project_for_discovery(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        files = self._discover_project_files(project)["files"]
        return self.kanban_service.preview_board_for_files(
            project['source_path'],
            files,
        )

    async def update_project_status(self, project_id: str, status: str):
        return await self.repository.update_project_lifecycle_status(
            project_id,
            status,
        )

    async def update_project_notes(self, project_id: str, notes: str):
        """Updates the notes for a project."""
        await self.repository.update_project_notes(project_id, notes)
        await self.log_history_event(
            project_id=project_id,
            action_type='note_added',
            description="Added a new note"
        )
        logger.info(f"Updated notes for project {project_id}")

    async def save_project_kanban(self, project_id: str, kanban_data: Dict[str, Any]):
        """Saves kanban board, updates file statuses in DB, and logs activity."""
        project = await self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")
        
        await self.kanban_service.save_board_and_sync(project_id, project['source_path'], kanban_data)

    async def update_file_status_with_kanban_sync(self, project_id: str, file_id: str, status: str):
        """Update file workflow status only in the project sidecar."""
        project = await self._get_project_for_discovery(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        files = self._discover_project_files(project)["files"]
        await self.kanban_service.update_file_status_sync(
            project_id,
            project['source_path'],
            file_id,
            status,
            files,
        )

    async def update_file_status(self, project_id: str, file_path: str, status: str):
        """Update a discovered file's workflow status in the sidecar."""
        files = await self.get_project_files(project_id)
        target_file = next((file for file in files if file["file_path"] == file_path), None)
        if target_file:
            await self.update_file_status_with_kanban_sync(
                project_id,
                target_file["file_id"],
                status,
            )
        else:
            logger.warning(f"File {file_path} not found in project {project_id} during status update.")

    async def delete_project(self, project_id: str, delete_source_files: bool = False):
        try:
            project = await self.get_project(project_id)
            if not project:
                return False

            await self.repository.delete_project(project_id)
            
            if delete_source_files and 'source_path' in project and os.path.exists(project['source_path']):
                try:
                    shutil.rmtree(project['source_path'])
                    logger.info(f"Deleted source directory: {project['source_path']}")
                except Exception as e:
                    logger.error(f"Failed to delete source directory {project['source_path']}: {e}")

            return True
                
        except Exception as e:
            logger.error(f"Failed to delete project: {e}")
            raise

    async def add_translation_path(self, project_id: str, translation_path: str):
        """
        Adds a translation directory to the project's configuration and refreshes files.
        """
        project = await self.get_project(project_id)
        if not project:
            logger.error(f"Project {project_id} not found")
            return

        source_path = project['source_path']
        json_manager = ProjectJsonManager(source_path)
        config = json_manager.get_config()
        translation_dirs = config.get('translation_dirs', [])

        abs_path = os.path.abspath(translation_path)

        if abs_path not in translation_dirs:
            translation_dirs.append(abs_path)
            json_manager.update_config({"translation_dirs": translation_dirs})
            logger.info("Registered translation output path for project %s", project_id)
            
            await self.log_history_event(
                project_id=project_id,
                action_type='path_registered',
                description="history.path_registered_desc"
            )
        else:
            logger.info("Translation output path already registered for project %s", project_id)

        # Incremental packages reuse the same date-based output directory. Even
        # when the directory is already registered, its files may have been
        # replaced or expanded by the latest run, so the project index must be
        # refreshed every time.
        await self.refresh_project_files(project_id)

    async def update_project_metadata(self, project_id: str, game_id: str, source_language: str):
        """
        Updates the project's metadata (game_id and source_language).
        """
        project = await self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        game_id = GAME_ID_ALIASES.get(game_id.lower(), game_id)

        await self.repository.update_project_metadata(project_id, game_id, source_language)

        try:
            json_manager = ProjectJsonManager(project['source_path'])
            json_manager.update_config({"source_language": source_language})
        except Exception as e:
            logger.error(f"Failed to update source_language in JSON for project {project_id}: {e}")
        
        logger.info(f"Updated metadata for project {project_id}: game_id={game_id}, source_language={source_language}")

    async def update_source_path(self, project_id: str, new_source_path: str):
        """
        Updates the project's source_path, migrating the .remis_project.json sidecar
        file if it exists at the old location but not at the new one.

        Raises:
            ValueError: If the project is not found or new_source_path is invalid.
        """
        project = await self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        old_source_path = project['source_path']
        new_source_path = os.path.abspath(new_source_path)

        # Normalize paths for comparison (case-insensitive on Windows)
        norm_old = os.path.normpath(old_source_path).replace("\\", "/").lower()
        norm_new = os.path.normpath(new_source_path).replace("\\", "/").lower()

        if norm_old == norm_new:
            logger.info(f"Source path unchanged for project {project_id}")
            return

        if not os.path.exists(new_source_path) or not os.path.isdir(new_source_path):
            raise ValueError(f"Source directory not found: {new_source_path}")

        # Migrate .remis_project.json sidecar if needed
        old_json_path = os.path.join(old_source_path, '.remis_project.json')
        new_json_path = os.path.join(new_source_path, '.remis_project.json')
        if os.path.exists(old_json_path) and not os.path.exists(new_json_path):
            try:
                shutil.copy2(old_json_path, new_json_path)
                logger.info(f"Migrated .remis_project.json sidecar to new source path: {new_source_path}")
            except Exception as exc:
                logger.error(f"Failed to copy .remis_project.json to new source path: {exc}")

        # Update database
        await self.repository.touch_project(project_id)
        await self.repository.update_project_source_path(project_id, new_source_path)

        logger.info(f"Updated source_path for project {project_id}: {old_source_path} -> {new_source_path}")

    async def promote_incremental_source(
        self,
        project_id: str,
        new_source_path: str,
    ) -> Dict[str, Any]:
        """Advance a project to the source snapshot used by a successful update.

        Copy-mode projects keep their stable Remis-managed root so project
        identity, notes, Kanban state, and translation-directory registration
        remain intact. Reference-mode projects advance their source pointer and
        carry the existing Remis sidecar state to the new source root.
        """
        project = await self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        current_source = Path(project["source_path"]).resolve()
        candidate_source = Path(
            self._normalize_source_root_path(
                new_source_path,
                project.get("game_id", ""),
            )
        ).resolve()
        if not candidate_source.is_dir():
            raise ValueError(f"Source directory not found: {candidate_source}")
        if current_source == candidate_source:
            await self.refresh_project_files(project_id)
            return {
                "mode": "unchanged",
                "source_path": str(current_source),
            }

        managed_root = Path(SOURCE_DIR).resolve()
        try:
            current_source.relative_to(managed_root)
            is_managed_copy = True
        except ValueError:
            is_managed_copy = False

        if is_managed_copy:
            game_profile = GAME_PROFILES_BY_ID.get(
                GAME_ID_ALIASES.get(
                    str(project.get("game_id") or "").lower(),
                    project.get("game_id"),
                )
            )
            from scripts.core.services.incremental_import_scope import incremental_import_scope
            import_items = incremental_import_scope(candidate_source, game_profile, self._get_import_scope_items)
            if not import_items:
                raise ValueError(
                    f"No supported project source files found in {candidate_source}"
                )

            copied_items: List[str] = []
            for source_item in import_items:
                relative_path = source_item.resolve().relative_to(candidate_source)
                destination = (current_source / relative_path).resolve()
                try:
                    destination.relative_to(current_source)
                except ValueError as exc:
                    raise ValueError(
                        f"Incremental source item escapes the managed project root: {source_item}"
                    ) from exc

                if destination.is_dir():
                    shutil.rmtree(destination)
                elif destination.exists():
                    destination.unlink()
                destination.parent.mkdir(parents=True, exist_ok=True)
                if source_item.is_dir():
                    shutil.copytree(source_item, destination)
                else:
                    shutil.copy2(source_item, destination)
                copied_items.append(relative_path.as_posix())

            await self.repository.touch_project(project_id)
            await self.refresh_project_files(project_id)
            await self.log_history_event(
                project_id=project_id,
                action_type="source_advanced",
                description="history.incremental_source_advanced_desc",
                metadata={
                    "mode": "managed_copy",
                    "selected_source_path": str(candidate_source),
                    "copied_items": copied_items,
                },
            )
            logger.info(
                "Advanced managed project source for %s from %s",
                project_id,
                candidate_source,
            )
            return {
                "mode": "managed_copy",
                "source_path": str(current_source),
                "selected_source_path": str(candidate_source),
                "copied_items": copied_items,
            }

        old_json_manager = ProjectJsonManager(str(current_source))
        old_config = old_json_manager.get_config()
        old_kanban = old_json_manager.get_kanban_data()
        await self.update_source_path(project_id, str(candidate_source))
        new_json_manager = ProjectJsonManager(str(candidate_source))
        new_json_manager.update_config(old_config)
        new_json_manager.save_kanban_data(old_kanban)
        await self.refresh_project_files(project_id)
        await self.log_history_event(
            project_id=project_id,
            action_type="source_advanced",
            description="history.incremental_source_advanced_desc",
            metadata={
                "mode": "reference",
                "selected_source_path": str(candidate_source),
            },
        )
        return {
            "mode": "reference",
            "source_path": str(candidate_source),
            "selected_source_path": str(candidate_source),
        }

    async def upload_project_translations(self, project_id: str) -> Dict[str, Any]:
        """
        Scans existing translation files in the project and uploads them to the archive.
        Delegates to TranslationArchiveService.
        """
        project = await self.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        logger.info(f"Starting upload_project_translations for project {project_id}")
        try:
            result = self.archive_service.upload_project_translations(
                project_id=project_id,
                project_name=project['name'],
                source_path=project['source_path'],
                source_lang_code=project.get('source_language', 'en')
            )
        except Exception as e:
            logger.error(f"archive_service.upload_project_translations failed for project {project_id}: {e}")
            return {"status": "error", "message": f"Archive service failure: {str(e)}"}
        
        if result.get('status') == 'success':
             match_count = result.get('match_count', 0)
             try:
                 await self.log_history_event(
                    project_id,
                    'archive_update',
                    "history.archive_update_desc",
                    metadata={"match_count": match_count}
                )
             except Exception as e:
                 logger.error(f"Failed to log history event for upload: {e}")
                 # Don't fail the whole request if history logging fails
        
        logger.info(f"Finished upload_project_translations for project {project_id}: {result.get('status')}")
        return result
