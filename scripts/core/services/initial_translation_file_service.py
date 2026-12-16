import asyncio
import logging
import os
from typing import Any, List, Optional

from scripts.core import file_builder
from scripts.core.archive_manager import archive_manager
from scripts.core.checkpoint_manager import CheckpointManager
from scripts.core.parallel_types import FileTask
from scripts.shared.services import project_manager
from scripts.app_settings import DEST_DIR, LANGUAGES, SOURCE_DIR
from scripts.utils import i18n


def sync_project_file_status(project_id: str, source_file_path: str):
    """Mark a file complete in the project-local sidecar."""
    try:
        import uuid

        file_id = str(uuid.uuid5(uuid.NAMESPACE_URL, source_file_path.lower().replace('\\', '/')))
        asyncio.run(
            project_manager.update_file_status_with_kanban_sync(
                project_id,
                file_id,
                "done",
            )
        )
    except Exception as e:
        logging.error(f"Failed to update project-local status for {os.path.basename(source_file_path)}: {e}")


def build_dest_dir(file_task: FileTask, target_lang: dict, output_folder_name: str, game_profile: dict) -> str:
    """Build the destination directory while preserving module and language-folder structure."""
    from scripts.core.services.translation_task_runtime import resolve_managed_output_path
    from scripts.core.game_adapters.registry import resource_adapter
    if resource_adapter(game_profile):
        return resolve_managed_output_path(
            output_folder_name, target_lang["code"], dest_root=DEST_DIR
        )
    known_lang_folders = set()
    for lang_def in LANGUAGES.values():
        if "name_en" in lang_def:
            known_lang_folders.add(lang_def["name_en"].lower())
        if "key" in lang_def:
            known_lang_folders.add(lang_def["key"][2:].lower())
        known_lang_folders.add("english")

    if file_task.file_path:
        relative_parts = [part for part in file_task.file_path.replace("\\", "/").split("/") if part]
        dir_parts = relative_parts[:-1] if relative_parts else []
        target_folder = target_lang["key"][2:]

        if game_profile.get("format_adapter_id") == "surviving_mars_csv":
            # ModItemLocTable files are selected by the mod's Lua
            # ``Language`` property, not by a Paradox language directory or
            # filename suffix. Preserve the source-relative CSV path.
            return resolve_managed_output_path(
                output_folder_name, *dir_parts, dest_root=DEST_DIR
            )

        if file_task.is_custom_loc:
            rel_after_custom_root = dir_parts[1:] if dir_parts and dir_parts[0].lower() == "customizable_localization" else dir_parts
            return resolve_managed_output_path(
                output_folder_name,
                "customizable_localization",
                target_folder,
                *rel_after_custom_root,
                dest_root=DEST_DIR,
            )

        replaced_lang_folder = False
        for index, part in enumerate(dir_parts):
            if part.lower() in known_lang_folders:
                dir_parts[index] = target_folder
                replaced_lang_folder = True
                break

        if not replaced_lang_folder:
            source_loc_folder = game_profile["source_localization_folder"]
            for index, part in enumerate(dir_parts):
                if part.lower() == source_loc_folder.lower():
                    dir_parts.insert(index + 1, target_folder)
                    replaced_lang_folder = True
                    break

        if not replaced_lang_folder:
            dir_parts.insert(0, target_folder)

        return resolve_managed_output_path(
            output_folder_name, *dir_parts, dest_root=DEST_DIR
        )

    if file_task.is_custom_loc:
        cust_loc_root = os.path.join(SOURCE_DIR, file_task.mod_name, "customizable_localization")
        rel = os.path.relpath(file_task.root, cust_loc_root)
        return resolve_managed_output_path(
            output_folder_name,
            "customizable_localization",
            target_lang["key"][2:],
            rel,
            dest_root=DEST_DIR,
        )

    if file_task.loc_root:
        rel_from_loc_root = os.path.relpath(file_task.root, file_task.loc_root)
        parts = rel_from_loc_root.split(os.sep)

        if parts and parts[0].lower() in known_lang_folders:
            parts[0] = target_lang["key"][2:]
        else:
            if parts[0] == ".":
                parts = [target_lang["key"][2:]]
            else:
                parts.insert(0, target_lang["key"][2:])

        new_rel_path = os.path.join(*parts)
        mod_root = os.path.join(SOURCE_DIR, file_task.mod_name)
        module_rel_path = os.path.relpath(file_task.loc_root, mod_root)
        return resolve_managed_output_path(
            output_folder_name, module_rel_path, new_rel_path, dest_root=DEST_DIR
        )

    source_loc_folder = game_profile["source_localization_folder"]
    source_loc_path = os.path.join(SOURCE_DIR, file_task.mod_name, source_loc_folder)

    if file_task.root.startswith(source_loc_path):
        rel = os.path.relpath(file_task.root, source_loc_path)
    else:
        rel = os.path.basename(file_task.root)

    parts = rel.split(os.sep)
    if parts and parts[0].lower() in known_lang_folders:
        parts[0] = target_lang["key"][2:]
        rel = os.path.join(*parts)
    else:
        rel = os.path.join(target_lang["key"][2:], rel)

    return resolve_managed_output_path(
        output_folder_name, source_loc_folder, rel, dest_root=DEST_DIR
    )


def handle_empty_file(
    file_info,
    original_lines,
    texts,
    key_map,
    source_lang,
    target_lang,
    game_profile,
    output_folder_name,
    mod_name,
    proofreading_tracker,
    version_id: Optional[int] = None,
    all_files_content: Optional[List[dict]] = None,
):
    temp_task = FileTask(
        filename=file_info["filename"],
        root=file_info["root"],
        original_lines=original_lines,
        texts_to_translate=texts,
        key_map=key_map,
        is_custom_loc=file_info["is_custom_loc"],
        target_lang=target_lang,
        source_lang=source_lang,
        game_profile=game_profile,
        mod_context="",
        provider_name="",
        output_folder_name=output_folder_name,
        source_dir=SOURCE_DIR,
        dest_dir=DEST_DIR,
        client=None,
        mod_name=mod_name,
        loc_root=file_info.get("loc_root", ""),
        file_path=file_info.get("file_path", file_info["filename"]),
        recovered_entries=file_info.get("recovered_entries", []),
    )
    dest_dir = build_dest_dir(temp_task, target_lang, output_folder_name, game_profile)
    os.makedirs(dest_dir, exist_ok=True)

    source_file_path = os.path.join(file_info["root"], file_info["filename"])
    if temp_task.recovered_entries:
        dest_file_path = file_builder.rebuild_and_write_file(
            original_lines,
            texts,
            [],
            key_map,
            dest_dir,
            file_info["filename"],
            source_lang,
            target_lang,
            game_profile,
            temp_task.recovered_entries,
        )
    else:
        dest_file_path = file_builder.create_fallback_file(
            source_file_path,
            dest_dir,
            file_info["filename"],
            source_lang,
            target_lang,
            game_profile,
        )

    if dest_file_path:
        proofreading_tracker.add_file_info({
            'source_path': source_file_path,
            'dest_path': dest_file_path,
            'translated_lines': 0,
            'filename': file_info["filename"],
            'is_custom_loc': file_info["is_custom_loc"]
        })

    if version_id and temp_task.recovered_entries:
        recovered_values = ["" for _ in temp_task.recovered_entries]
        archive_manager.archive_translated_results(
            version_id,
            {temp_task.file_path or temp_task.filename: recovered_values},
            all_files_content or [file_info],
            target_lang.get("code"),
            **({"shell_config": target_lang} if target_lang.get("code") == "custom" else {}),
        )


def finalize_translated_file(
    file_task: FileTask,
    translated_texts: List[str],
    is_failed: bool,
    target_lang: dict,
    output_folder_name: str,
    game_profile: dict,
    proofreading_tracker: Any,
    checkpoint_manager: CheckpointManager,
    project_id: Optional[str],
    version_id: Optional[int],
    all_files_content: List[dict],
    progress_metadata: Optional[dict] = None,
):
    """Write translated content, update trackers, and archive the result."""
    source_texts = file_task.all_source_texts or file_task.texts_to_translate
    key_map = file_task.all_key_map or file_task.key_map
    if file_task.all_source_texts is not None:
        assembled = list(source_texts)
        for index, translation in file_task.reference_translations.items():
            assembled[index] = translation
        if not is_failed:
            for index, translation in zip(file_task.model_result_positions, translated_texts):
                assembled[index] = translation
        translated_texts = assembled

    dest_dir = build_dest_dir(file_task, target_lang, output_folder_name, game_profile)
    os.makedirs(dest_dir, exist_ok=True)

    from scripts.core.translation_diagnostic_texts import file_output, initial_origin
    with file_output(file_task.file_path or file_task.filename, initial_origin(file_task, is_failed)):
        dest_file_path = file_builder.rebuild_and_write_file(
            file_task.original_lines,
            source_texts,
            translated_texts,
            key_map,
            dest_dir,
            file_task.filename,
            file_task.source_lang,
            file_task.target_lang,
            file_task.game_profile,
            file_task.recovered_entries,
        )

    source_file_path = os.path.join(file_task.root, file_task.filename)
    if dest_file_path:
        proofreading_tracker.add_file_info({
            'source_path': source_file_path,
            'dest_path': dest_file_path,
            'translated_lines': len(translated_texts),
            'filename': file_task.filename,
            'is_custom_loc': file_task.is_custom_loc,
            'translation_failed': is_failed,
        })
        logging.info(i18n.t("file_build_completed", filename=os.path.basename(dest_file_path)))

    if version_id and not is_failed:
        archive_values = list(translated_texts)
        archive_values.extend("" for _ in file_task.recovered_entries)
        options = (
            {"shell_config": target_lang} if target_lang.get("code") == "custom" else {}
        )
        archive_manager.archive_translated_results(
            version_id,
            {file_task.file_path or file_task.filename: archive_values},
            all_files_content,
            target_lang.get("code"),
            **options,
        )

    if not is_failed:
        # V2 checkpoints use project-relative paths. Keep the basename fallback
        # for legacy/test checkpoint adapters that do not expose V2 progress.
        checkpoint_identity = file_task.filename
        if hasattr(checkpoint_manager, "progress"):
            checkpoint_identity = (file_task.file_path or file_task.filename).replace("\\", "/")
            checkpoint_manager.mark_file_completed(
                checkpoint_identity,
                progress_metadata=progress_metadata,
            )
        else:
            checkpoint_manager.mark_file_completed(checkpoint_identity)

    if project_id and not is_failed:
        sync_project_file_status(project_id, source_file_path)
