import logging
import os
import uuid
from typing import List, Dict, Any, Optional, Callable
from pathlib import Path
from time import perf_counter

from scripts.app_settings import DEST_DIR
from scripts.shared.services import project_manager
from scripts.core.services.incremental_snapshot_service import IncrementalSnapshotService
from scripts.core.services.incremental_diff_service import IncrementalDiffService
from scripts.core.services.incremental_build_service import IncrementalBuildService
from scripts.core.services.incremental_archive_service import IncrementalArchiveService
from scripts.core.services.incremental_result_service import report_embedded_workshop_failure
from scripts.core.services.incremental_package_service import IncrementalPackageService
from scripts.core.game_adapters.registry import resource_adapter
from scripts.core.services.incremental_preparation_service import IncrementalPreparationService
from scripts.core.services.incremental_translation_service import IncrementalTranslationService
from scripts.core.services.workshop_issue_export_service import WorkshopIssueExportService, resolve_dynamic_valid_tags
from scripts.core.services.embedded_workshop_service import run_embedded_workshop
from scripts.core.services.vanilla_reference_factory import create_reference_resolver
from scripts.core.services.translation_context_service import prepare_context_with_warnings
from scripts.core.services.translation_context_gate import (
    prepare_and_require_workflow_context,
)
from scripts.core.services.provider_runtime import handler_for_selection

logger = logging.getLogger(__name__)


def _build_aggregated_progress(
    data: Dict[str, Any],
    lang_index: int,
    total_langs: int,
    target_lang_code: str,
) -> Dict[str, Any]:
    normalized_total = max(total_langs, 1)
    local_percent = max(0, min(int(data.get("percent", 0) or 0), 100))
    aggregate_percent = int(((lang_index + (local_percent / 100.0)) / normalized_total) * 100)

    progress_data = dict(data)
    progress_data["percent"] = max(0, min(aggregate_percent, 100))
    progress_data["target_lang"] = target_lang_code
    progress_data["current_target_lang"] = target_lang_code
    progress_data["current_target_index"] = lang_index + 1
    progress_data["total_target_langs"] = total_langs
    return progress_data


def _prepare_language_translation(
    *,
    preparation_service: IncrementalPreparationService,
    reference_reuse: Optional[Dict[str, Any]],
    game_profile: Dict[str, Any],
    source_lang_info: Dict[str, Any],
    target_lang_info: Dict[str, Any],
    current_files_data: List[Dict[str, Any]],
    history_index: Dict[Any, Any],
    diff_service: IncrementalDiffService,
    mod_context: str,
    selected_provider: str,
    source_path: str,
    lang_output_dir: Path,
    lang_index: int,
    total_target_langs: int,
    target_lang_code: str,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]],
    lang_telemetry: Dict[str, Any],
    project_name: str,
) -> tuple[Dict[str, Any], List[Dict[str, Any]], List[Any], List[Dict[str, Any]], List[Dict[str, str]], Path]:
    reference_resolver = create_reference_resolver(
        reference_reuse,
        game_profile=game_profile,
        source_lang=source_lang_info,
        target_lang=target_lang_info,
    )
    preparation_started_at = perf_counter()
    result = preparation_service.prepare_language_update(
        current_files_data=current_files_data,
        history_index=history_index,
        diff_service=diff_service,
        target_lang_info=target_lang_info,
        source_lang_info=source_lang_info,
        game_profile=game_profile,
        mod_context=mod_context,
        selected_provider=selected_provider,
        source_path=source_path,
        base_output_dir=lang_output_dir,
        total_targets=total_target_langs if resource_adapter(game_profile) else 1,
        progress_callback=(
            (lambda data: progress_callback(_build_aggregated_progress(
                data, lang_index, total_target_langs, target_lang_code
            ))) if progress_callback else None
        ),
        reference_resolver=reference_resolver,
    )
    summary = result["summary"]
    file_tasks_for_ai = result["file_tasks_for_ai"]
    lang_telemetry.update({
        "prepare_ms": round((perf_counter() - preparation_started_at) * 1000, 1),
        "source_files": len(current_files_data),
        "dirty_files": len(file_tasks_for_ai),
        "dirty_entries": summary["new"] + summary["changed"],
        "model_submitted": sum(len(task.texts_to_translate) for task in file_tasks_for_ai),
        **result["reference_metrics"],
    })
    for task in file_tasks_for_ai:
        task.mod_name = project_name
    logger.info(
        "Prepared language update for %s (%s): summary=%s, processing_records=%s, file_tasks_for_ai=%s",
        project_name,
        target_lang_code,
        summary,
        len(result["processing_records"]),
        len(file_tasks_for_ai),
    )
    return (
        summary,
        result["processing_records"],
        file_tasks_for_ai,
        result["file_summaries"],
        result["reference_protected_entries"],
        result["lang_output_dir"],
    )


async def run_incremental_update(
    project_id: str, target_lang_infos: List[Dict[str, Any]],
    source_lang_info: Dict[str, Any], game_profile: Dict[str, Any],
    selected_provider: str = "gemini", model_name: Optional[str] = None,
    batch_size_limit: Optional[int] = None, source_context_overlap: int = 0,
    concurrency_limit: Optional[int] = None, rpm_limit: Optional[int] = None,
    mod_context: str = "", dry_run: bool = False,
    custom_source_path: Optional[str] = None, use_resume: bool = True,
    embedded_workshop: Optional[Dict[str, Any]] = None,
    reference_reuse: Optional[Dict[str, Any]] = None,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    use_project_context: bool = False, context_release_id: Optional[str] = None,
    context_character_budget: int = 4000, context_service: Any = None,
    snapshot_service: Any = None,
    translation_context_mode: Optional[str] = None, stale_choice: Optional[str] = None,
    stale_acknowledgement: Optional[Dict[str, Any]] = None,
    provider_runtime: Any = None,
) -> Dict[str, Any]:
    """Run the incremental translation workflow for multiple target languages."""
    project = await project_manager.get_project(project_id)
    if not project:
        return {"status": "error", "message": f"Project {project_id} not found"}
    source_path = custom_source_path or project['source_path']
    project_name = project['name']
    target_codes_str = ", ".join([lang['code'] for lang in target_lang_infos])
    logger.info(f"Starting incremental update for: {project_name} -> [{target_codes_str}]")
    logger.info(f"Scanning source path: {source_path}")
    workflow_started_at = perf_counter()
    incremental_snapshot_service = IncrementalSnapshotService()
    diff_service = IncrementalDiffService()
    build_service = IncrementalBuildService()
    incremental_archive_service = IncrementalArchiveService()
    package_service = IncrementalPackageService()
    preparation_service = IncrementalPreparationService()
    translation_service = IncrementalTranslationService()
    workshop_issue_exporter = WorkshopIssueExportService()
    run_id = str(uuid.uuid4())
    snapshot_started_at = perf_counter()
    current_files_data = incremental_snapshot_service.build_snapshot(source_path, source_lang_info, progress_callback, game_profile=game_profile)
    snapshot_elapsed_ms = round((perf_counter() - snapshot_started_at) * 1000, 1)
    logger.info(f"Snapshot build completed for {project_name}: {len(current_files_data)} source files detected.")

    if not current_files_data:
        logger.warning(f"No source files found in {source_path}")
        return {
            "status": "warning", 
            "message": f"No source files found. Please verify the source language setting.",
            "summary": {"total": 0, "new": 0, "changed": 0, "unchanged": 0}
        }

    context_selection, overall_warnings = prepare_and_require_workflow_context(prepare_context_with_warnings, (project_id, current_files_data, use_project_context or translation_context_mode == "archive", context_release_id, context_character_budget, context_service, snapshot_service), translation_context_mode, {"stale_choice": stale_choice, "stale_acknowledgement": stale_acknowledgement})
    is_multilang = len(target_lang_infos) > 1
    shared_output_dir = None
    shared_output_folder_name = None
    shared_path_registered = False

    if not dry_run and is_multilang:
        package_started_at = perf_counter()
        shared_package_info = package_service.prepare_output_package(
            project_name=project_name,
            source_path=source_path,
            target_lang_info=target_lang_infos[0],
            game_profile=game_profile,
            output_folder_name=package_service.build_multilang_output_folder_name(project_name),
            clean_existing=True,
        )
        shared_output_dir = shared_package_info["package_root"]
        shared_output_folder_name = shared_package_info["output_folder_name"]
        output_dirs = [str(shared_output_dir)]
        shared_package_prepare_ms = round((perf_counter() - package_started_at) * 1000, 1)
        logger.info(f"Prepared shared incremental package root for {project_name}: {shared_output_dir}")
    else:
        shared_package_prepare_ms = None

    # Initialize overall summary
    overall_summary = {"total": 0, "new": 0, "changed": 0, "unchanged": 0}
    output_dirs = output_dirs if not dry_run and is_multilang else []
    overall_file_summaries = []
    workshop_issue_exports = []
    per_language_exports = []
    telemetry = {
        "snapshot_ms": snapshot_elapsed_ms,
        "languages": [],
    }

    # Process EACH target language independently
    total_target_langs = len(target_lang_infos)
    for lang_index, target_lang_info in enumerate(target_lang_infos):
        target_lang_code = target_lang_info['code']
        logger.info(f"--- Processing Target Language: {target_lang_code} ---")
        if is_multilang and shared_output_dir is not None and shared_output_folder_name is not None:
            output_folder_name = shared_output_folder_name
            lang_output_dir = shared_output_dir
        else:
            output_folder_name = package_service.build_output_folder_name(project_name, target_lang_info)
            lang_output_dir = Path(DEST_DIR) / output_folder_name
        lang_telemetry = {"target_lang": target_lang_code}

        if not dry_run:
            if is_multilang and shared_output_dir is not None and shared_output_folder_name is not None:
                lang_telemetry["package_prepare_ms"] = shared_package_prepare_ms
            else:
                package_started_at = perf_counter()
                package_info = package_service.prepare_output_package(
                    project_name=project_name,
                    source_path=source_path,
                    target_lang_info=target_lang_info,
                    game_profile=game_profile,
                )
                lang_output_dir = package_info["package_root"]
                output_folder_name = package_info["output_folder_name"]
                if str(lang_output_dir) not in output_dirs:
                    output_dirs.append(str(lang_output_dir))
                lang_telemetry["package_prepare_ms"] = round((perf_counter() - package_started_at) * 1000, 1)
                logger.info(f"Prepared incremental package root for {project_name} ({target_lang_code}): {lang_output_dir}")
        
        if progress_callback:
            progress_callback(_build_aggregated_progress({
                "stage": "Preparing",
                "stage_code": "loading_archive",
                "percent": 15,
                "message": f"Pre-fetching archive for {target_lang_code}..."
            }, lang_index, total_target_langs, target_lang_code))

        archive_started_at = perf_counter()
        all_entries = incremental_archive_service.get_language_entries(
            project_id=project_id,
            language_code=target_lang_code,
            **({"shell_config": target_lang_info} if target_lang_code == "custom" else {}),
        )
        baseline_info = incremental_archive_service.get_language_baseline(
            project_id=project_id,
            language_code=target_lang_code,
        )
        lang_telemetry["archive_fetch_ms"] = round((perf_counter() - archive_started_at) * 1000, 1)
        logger.info(f"Pre-fetched {len(all_entries)} archive entries for {project_name}.")
        if baseline_info:
            lang_telemetry["archive_baseline"] = {
                "language": target_lang_code,
                "version_id": baseline_info.get("id"),
                "created_at": baseline_info.get("created_at"),
                "last_translation_at": baseline_info.get("last_translation_at"),
                "translated_count": baseline_info.get("translated_count"),
            }
        history_index = diff_service.build_history_index(all_entries)
        (
            summary,
            processing_records,
            file_tasks_for_ai,
            file_summaries,
            reference_protected_entries,
            lang_output_dir,
        ) = _prepare_language_translation(
            preparation_service=preparation_service,
            reference_reuse=reference_reuse,
            game_profile=game_profile,
            source_lang_info=source_lang_info,
            target_lang_info=target_lang_info,
            current_files_data=current_files_data,
            history_index=history_index,
            diff_service=diff_service,
            mod_context=mod_context,
            selected_provider=selected_provider,
            source_path=source_path,
            lang_output_dir=lang_output_dir,
            lang_index=lang_index,
            total_target_langs=total_target_langs,
            target_lang_code=target_lang_code,
            progress_callback=progress_callback,
            lang_telemetry=lang_telemetry,
            project_name=project_name,
        )

        # Aggregate summaries
        overall_summary["total"] += summary["total"]
        overall_summary["new"] += summary["new"]
        overall_summary["changed"] += summary["changed"]
        overall_summary["unchanged"] += summary["unchanged"]
        overall_file_summaries.extend([
            {
                **file_summary,
                "target_lang": target_lang_code,
            }
            for file_summary in file_summaries
        ])
        telemetry["languages"].append(lang_telemetry)

        if dry_run:
            continue
        if not use_resume:
            from scripts.core.checkpoint_manager import CheckpointManager
            checkpoint_mgr = CheckpointManager(str(lang_output_dir))
            checkpoint_mgr.clear_checkpoint()

        try:
            translation_started_at = perf_counter()
            translated_results, warnings = translation_service.translate_dirty_files(
                file_tasks_for_ai=file_tasks_for_ai,
                selected_provider=selected_provider,
                model_name=model_name,
                target_lang_code=target_lang_code,
                batch_size_limit=batch_size_limit,
                source_context_overlap=source_context_overlap,
                concurrency_limit=concurrency_limit,
                rpm_limit=rpm_limit,
                progress_callback=(
                    (lambda data, idx=lang_index, total=total_target_langs, code=target_lang_code:
                        progress_callback(_build_aggregated_progress(data, idx, total, code)))
                    if progress_callback else None
                ), context_selection=context_selection, provider_runtime=provider_runtime,
            )
            lang_telemetry["translation_ms"] = round((perf_counter() - translation_started_at) * 1000, 1)
            overall_warnings.extend(warnings)
        except RuntimeError as e:
            return {"status": "error", "message": str(e)}

        build_started_at = perf_counter()
        build_result = build_service.build_language_output(
            processing_records=processing_records,
            translated_results=translated_results,
            source_path=source_path,
            lang_output_dir=lang_output_dir,
            source_lang_info=source_lang_info,
            target_lang_info=target_lang_info,
            game_profile=game_profile,
        )
        lang_telemetry["build_ms"] = round((perf_counter() - build_started_at) * 1000, 1)
        written_files = build_result["written_files"]
        incremental_archive_service.archive_before_empty_output_failure(
            project_id, project_name, target_lang_info, build_result, overall_warnings)
        build_service.collect_output_warnings(build_result, overall_warnings)
        dynamic_valid_tags = resolve_dynamic_valid_tags(game_profile, source_path)

        workshop_export_started_at = perf_counter()
        export_result = workshop_issue_exporter.export_for_output(
            output_root=lang_output_dir,
            source_root=source_path,
            source_lang_info=source_lang_info,
            target_lang_info=target_lang_info,
            game_profile=game_profile,
            workflow="incremental",
            project_name=project_name,
            project_id=project_id or "",
            run_id=run_id,
            dynamic_valid_tags=dynamic_valid_tags,
        )
        lang_telemetry["workshop_export_ms"] = round((perf_counter() - workshop_export_started_at) * 1000, 1)
        if embedded_workshop and embedded_workshop.get("enabled", True):
            try:
                embedded_workshop_started_at = perf_counter()
                workshop_config = dict(embedded_workshop)
                workshop_config["protected_entries"] = reference_protected_entries
                workshop_summary = await run_embedded_workshop(
                    output_root=lang_output_dir,
                    source_root=source_path,
                    project_id=project_id,
                    project_name=project_name,
                    source_lang_info=source_lang_info,
                    target_lang_info=target_lang_info,
                    game_profile=game_profile,
                    workflow="incremental",
                    run_id=run_id,
                    config=workshop_config,
                    fallback_provider=selected_provider,
                    fallback_model=model_name,
                    fallback_concurrency=concurrency_limit,
                    fallback_batch_size=batch_size_limit,
                    fallback_rpm=rpm_limit,
                    dynamic_valid_tags=dynamic_valid_tags,
                    progress_callback=(
                        (lambda data, idx=lang_index, total=total_target_langs, code=target_lang_code:
                            progress_callback(_build_aggregated_progress(data, idx, total, code)))
                        if progress_callback else None
                    ),
                )
                lang_telemetry["embedded_workshop_ms"] = round((perf_counter() - embedded_workshop_started_at) * 1000, 1)
                export_result = {
                    **export_result,
                    "issue_count": workshop_summary.get("remaining_count", export_result.get("issue_count", 0)),
                    "issues": workshop_summary.get("issues", []),
                    "issues_path": workshop_summary.get("issues_path", export_result.get("issues_path")),
                    "sidecar_path": workshop_summary.get("sidecar_path", export_result.get("sidecar_path")),
                    "embedded_workshop": workshop_summary,
                }
                logger.info(
                    "Embedded workshop finished for %s: fixed=%s failed=%s remaining=%s provider=%s model=%s",
                    target_lang_code,
                    workshop_summary.get("fixed_count", 0),
                    workshop_summary.get("failed_count", 0),
                    workshop_summary.get("remaining_count", 0),
                    workshop_summary.get("provider"),
                    workshop_summary.get("model"),
                )
            except Exception:
                lang_telemetry["embedded_workshop_ms"] = round((perf_counter() - embedded_workshop_started_at) * 1000, 1)
                export_result = report_embedded_workshop_failure(export_result, overall_warnings, target_lang_code)
        lang_telemetry["workshop_issue_count"] = export_result.get("issue_count", 0)
        lang_telemetry["workshop_issues_path"] = export_result.get("issues_path")
        per_language_exports.append({
            "target_lang": target_lang_code,
            **export_result,
        })
        logger.info(
            f"Exported {export_result.get('issue_count', 0)} workshop issues for "
            f"{project_name} ({target_lang_code}) to {export_result.get('issues_path')}"
        )

        metadata_handler = None if any((resource_adapter(game_profile), target_lang_code == "custom")) else handler_for_selection(selected_provider, model_name, provider_runtime)
        if metadata_handler and metadata_handler.client and (not is_multilang or target_lang_info == target_lang_infos[0]):
            metadata_started_at = perf_counter()
            package_service.process_metadata(
                project_name=project_name,
                source_path=source_path,
                handler=metadata_handler,
                source_lang_info=source_lang_info,
                target_lang_info=target_lang_info,
                output_folder_name=output_folder_name,
                mod_context=mod_context,
                game_profile=game_profile,
            )
            lang_telemetry["metadata_ms"] = round((perf_counter() - metadata_started_at) * 1000, 1)

        archive_write_started_at = perf_counter()
        new_version_id = incremental_archive_service.archive_built_output(
            project_id, project_name, target_lang_info, build_result, overall_warnings,
        )
        if new_version_id:
            export_result = {
                **export_result,
                **workshop_issue_exporter.update_export_metadata(
                    output_root=lang_output_dir,
                    project_id=project_id or "",
                    run_id=run_id,
                    source_version_id=new_version_id,
                ),
                "source_version_id": new_version_id,
            }
            for issue in export_result.get("issues", []):
                issue["project_id"] = project_id or ""
                issue["run_id"] = run_id
                issue["source_version_id"] = new_version_id
            if per_language_exports:
                per_language_exports[-1] = {
                    **per_language_exports[-1],
                    **export_result,
                    "source_version_id": new_version_id,
                }
        lang_telemetry["archive_write_ms"] = round((perf_counter() - archive_write_started_at) * 1000, 1)
        lang_telemetry["total_ms"] = round(
            sum(
                value
                for key, value in lang_telemetry.items()
                if key.endswith("_ms") and isinstance(value, (int, float))
            ),
            1,
        )

        # 6. Log History for THIS language
        await project_manager.log_history_event(
            project_id=project_id,
            action_type="translate",
            description="history.incremental_translate_desc",
            snapshot_id=new_version_id,
            metadata={
                "summary": summary,
                "output_dir": str(lang_output_dir),
                "files_count": len(written_files),
                "target_lang": target_lang_code,
                "new_count": summary["new"],
                "changed_count": summary["changed"],
                "unchanged_count": summary["unchanged"],
                "is_multilang_incremental": is_multilang,
            }
        )
        if not shared_path_registered:
            await project_manager.add_translation_path(project_id, str(shared_output_dir or lang_output_dir))
            shared_path_registered = True

    if not dry_run and is_multilang and shared_output_dir is not None:
        merged_export = workshop_issue_exporter.merge_exports(
            output_root=shared_output_dir,
            export_items=per_language_exports,
            project_id=project_id or "",
            run_id=run_id,
        )
        workshop_issue_exports = [{
            "target_lang": "all",
            **merged_export,
        }]
        logger.info(
            f"Merged {sum(item.get('issue_count', 0) for item in per_language_exports)} workshop issues for "
            f"{project_name} into {merged_export.get('issues_path')}"
        )
    else:
        workshop_issue_exports = per_language_exports

    if dry_run:
        telemetry["total_ms"] = round((perf_counter() - workflow_started_at) * 1000, 1)
        logger.info(f"Dry-run completed for {project_name}: overall_summary={overall_summary}")
        if progress_callback:
            progress_callback({
                "stage": "Completed",
                "stage_code": "completed",
                "percent": 100,
                "message": "Pre-scan completed.",
                "status": "completed", # Redundant but helps
                "summary": overall_summary,
                "file_summaries": overall_file_summaries,
                "telemetry": telemetry,
            })
        return {
            "status": "success",
            "summary": overall_summary,
            "file_summaries": overall_file_summaries,
            "telemetry": telemetry,
            "workshop_issue_exports": workshop_issue_exports, "context": context_selection.metadata,
        }

    telemetry["total_ms"] = round((perf_counter() - workflow_started_at) * 1000, 1)
    return {
        "status": "success", 
        "summary": overall_summary, 
        "warnings": overall_warnings, 
        "output_dir": output_dirs[0] if len(output_dirs) == 1 else DEST_DIR,
        "output_dirs": output_dirs,
        "file_summaries": overall_file_summaries,
        "telemetry": telemetry,
        "workshop_issue_exports": workshop_issue_exports,
        "warning_count": len(overall_warnings), "context": context_selection.metadata,
        "history_desc": f"Built incremental updates for {len(target_lang_infos)} languages."
    }
