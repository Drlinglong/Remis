import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from scripts.app_settings import GAME_PROFILES_BY_ID, LANGUAGE_BY_CODE
from scripts.core import archive_manager as archive_module
from scripts.core.archive_result_persistence import ArchivePersistenceError
from scripts.core.parallel_processor import ParallelProcessor
from scripts.core.services import agent_incremental_preview_service, incremental_package_service
from scripts.core.services import incremental_translation_service
from scripts.core.services.incremental_archive_service import IncrementalArchiveService
from scripts.core.services.incremental_translation_service import IncrementalTranslationService
from scripts.core.services.incremental_result_service import build_incremental_task_result
from scripts.workflows import update_translate

SOURCE = "localization/english/ut_l_english.yml"
SHELL = {"name": "Italian", "code": "custom", "key": "l_english", "folder_prefix": "it-"}


@pytest.mark.asyncio
async def test_shell_only_translates_delta_and_keeps_an_english_package(tmp_path, monkeypatch):
    source = tmp_path / "source"
    path = source / SOURCE
    path.parent.mkdir(parents=True)
    path.write_text('l_english:\n keep:0 "Retain this text"\n new:0 "Add [concept_new] text"\n', encoding="utf-8-sig")
    metadata = source / ".metadata/metadata.json"
    metadata.parent.mkdir()
    metadata.write_text(json.dumps({"id": "original", "supported_game_version": "1.15.*"}), encoding="utf-8")
    output_root = tmp_path / "output"
    monkeypatch.setattr(incremental_package_service, "DEST_DIR", str(output_root))
    monkeypatch.setattr(update_translate, "DEST_DIR", str(output_root))
    monkeypatch.setattr(update_translate.project_manager, "get_project", AsyncMock(
        return_value={"name": "Utopia Italian", "source_path": str(source)},
    ))
    monkeypatch.setattr(update_translate.project_manager, "add_translation_path", AsyncMock())
    monkeypatch.setattr(update_translate.project_manager, "log_history_event", AsyncMock())
    archived = [{"file_path": SOURCE, "key": "keep:0", "original": "Retain this text", "translation": "Conserva"}]
    monkeypatch.setattr(IncrementalArchiveService, "get_language_entries", lambda self, **kwargs: archived)
    monkeypatch.setattr(IncrementalArchiveService, "get_language_baseline", lambda self, **kwargs: None)
    persist = Mock(return_value=7)
    monkeypatch.setattr(IncrementalArchiveService, "archive_language_result", persist)

    def translate(self, file_tasks_for_ai, target_lang_code, **kwargs):
        assert target_lang_code == "custom"
        assert len(file_tasks_for_ai) == 1
        assert file_tasks_for_ai[0].target_lang == SHELL
        assert file_tasks_for_ai[0].texts_to_translate == ["Add [concept_new] text"]
        return {SOURCE: ["Aggiungi il testo [concept_new]"]}, []

    monkeypatch.setattr(IncrementalTranslationService, "translate_dirty_files", translate)
    handler = Mock(side_effect=AssertionError("Shell metadata must not invoke a provider"))
    monkeypatch.setattr(update_translate, "handler_for_selection", handler)
    args = {
        "project_id": "project", "target_lang_infos": [SHELL],
        "source_lang_info": LANGUAGE_BY_CODE["en"], "game_profile": GAME_PROFILES_BY_ID["victoria3"],
        "translation_context_mode": "none", "use_resume": False,
    }
    first = await update_translate.run_incremental_update(**args)
    second = await update_translate.run_incremental_update(**args)
    assert first["status"] == second["status"] == "success"
    root = Path(first["output_dirs"][0])
    other_root = Path(second["output_dirs"][0])
    assert root != other_root
    assert root.name.startswith("it-")
    translated = (root / SOURCE).read_bytes()
    assert translated.startswith(b"\xef\xbb\xbf")
    assert translated.decode("utf-8-sig").splitlines() == [
        "l_english:", ' keep:0 "Conserva"', ' new:0 "Aggiungi il testo [concept_new]"',
    ]
    output_metadata = json.loads((root / ".metadata/metadata.json").read_text(encoding="utf-8"))
    other_metadata = json.loads((other_root / ".metadata/metadata.json").read_text(encoding="utf-8"))
    assert len({output_metadata["id"], other_metadata["id"], "original"}) == 3
    assert output_metadata["supported_game_version"] == other_metadata["supported_game_version"] == "1.15.*"
    assert (other_root / SOURCE).read_bytes() == translated
    assert persist.call_args.kwargs["target_lang_code"] == "custom"
    assert persist.call_args.kwargs["archive_results"] == {SOURCE: ["Conserva", "Aggiungi il testo [concept_new]"]}
    handler.assert_not_called()
    persist.side_effect = ArchivePersistenceError("Injected archive rejection")
    unarchived = await update_translate.run_incremental_update(**args)
    assert unarchived["status"] == "success"
    assert [warning["code"] for warning in unarchived["warnings"]] == ["incremental_archive_write_failed"]
    assert (Path(unarchived["output_dir"]) / SOURCE).read_bytes() == translated
    failure = Mock(side_effect=RuntimeError("Injected translation failure"))
    monkeypatch.setattr(IncrementalTranslationService, "translate_dirty_files", failure)
    failed = await update_translate.run_incremental_update(**args)
    assert failed["status"] == "error"
    failure.assert_called_once()
    assert persist.call_count == 3
    for folder in (root, other_root):
        assert (folder / SOURCE).read_bytes() == translated
        assert (folder / ".metadata/metadata.json").is_file()


@pytest.mark.parametrize("invalid_metadata", ["[]", "{"])
def test_invalid_shell_metadata_fails_before_allocating_output(tmp_path, monkeypatch, invalid_metadata):
    source = tmp_path / "source"
    metadata = source / ".metadata/metadata.json"
    metadata.parent.mkdir(parents=True)
    metadata.write_text(invalid_metadata, encoding="utf-8")
    output_root = tmp_path / "output"
    monkeypatch.setattr(incremental_package_service, "DEST_DIR", str(output_root))

    with pytest.raises(ValueError):
        incremental_package_service.IncrementalPackageService().prepare_output_package(
            "Fixture", str(source), SHELL, GAME_PROFILES_BY_ID["victoria3"],
        )
    assert not output_root.exists()


@pytest.mark.asyncio
async def test_shell_retry_only_submits_untranslated_entries(tmp_path, monkeypatch):
    source = tmp_path / "source"
    (source / ".metadata").mkdir(parents=True)
    failed_file = "localization/english/failed_l_english.yml"
    for file, lines in {
        SOURCE: ' keep:0 "Keep"\n success:0 "New good"\n',
        failed_file: ' keep_failed:0 "Still valid"\n missing:0 "Retry me"\n',
    }.items():
        path = source / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("l_english:\n" + lines, encoding="utf-8-sig")

    monkeypatch.setattr(archive_module, "MODS_CACHE_DB_PATH", str(tmp_path / "archive.sqlite"))
    archive = archive_module.ArchiveManager()
    archive.initialize_database()
    monkeypatch.setattr(update_translate, "IncrementalArchiveService", lambda: IncrementalArchiveService(archive))
    monkeypatch.setattr(incremental_package_service, "DEST_DIR", str(tmp_path / "output"))
    monkeypatch.setattr(update_translate.project_manager, "get_project", AsyncMock(
        return_value={"name": "Shell fixture", "source_path": str(source),
                      "game_id": "victoria3", "source_language": "en"},
    ))
    monkeypatch.setattr(update_translate.project_manager, "add_translation_path", AsyncMock())
    monkeypatch.setattr(update_translate.project_manager, "log_history_event", AsyncMock())
    service = IncrementalArchiveService(archive)
    seed = [
        {"filename": Path(file).name, "file_path": file, "texts_to_translate": [text],
         "key_map": [{"key_part": key}]}
        for file, key, text in [(SOURCE, "keep:0", "Keep"), (failed_file, "keep_failed:0", "Still valid")]
    ]
    submissions = []

    def translate(self, file_tasks_for_ai, **kwargs):
        submissions.append({task.filename: task.texts_to_translate for task in file_tasks_for_ai})
        if len(submissions) == 1:
            return {SOURCE: ["Nuovo"]}, []
        return {failed_file: ["Riprovato"]}, []

    monkeypatch.setattr(IncrementalTranslationService, "translate_dirty_files", translate)
    args = {
        "project_id": "project", "target_lang_infos": [SHELL],
        "source_lang_info": LANGUAGE_BY_CODE["en"], "game_profile": GAME_PROFILES_BY_ID["victoria3"],
        "translation_context_mode": "none", "use_resume": False,
    }
    try:
        service.archive_language_result(
            "project", "Shell fixture", "custom", seed, {SOURCE: ["Conserva"], failed_file: ["Valido"]},
            shell_config=SHELL,
        )
        monkeypatch.setattr(agent_incremental_preview_service, "IncrementalArchiveService", lambda: service)
        preview_args = {"project_manager": update_translate.project_manager, "target_lang_codes": ["custom"]}
        preview = await agent_incremental_preview_service.build_incremental_preview(
            "project", custom_lang_config=SHELL, **preview_args,
        )
        assert preview["summary"]["model_submitted"] == 2
        with pytest.raises(ValueError, match="different shell-language"):
            await agent_incremental_preview_service.build_incremental_preview(
                "project", custom_lang_config={**SHELL, "name": "Dutch"}, **preview_args,
            )
        first = await update_translate.run_incremental_update(**args)
        assert first["status"] == "success"
        assert [(item["code"], item["filename"]) for item in first["warnings"]] == [
            ("shell_incremental_file_failed", failed_file),
        ]
        assert (Path(first["output_dir"]) / SOURCE).is_file()
        assert not (Path(first["output_dir"]) / failed_file).exists()
        second = await update_translate.run_incremental_update(**args)
        assert second["warning_count"] == 0
        assert submissions == [
            {SOURCE: ["New good"], failed_file: ["Retry me"]},
            {failed_file: ["Retry me"]},
        ]
        assert "Valido" in (Path(second["output_dir"]) / failed_file).read_text(encoding="utf-8-sig")
    finally:
        archive.close()


def test_shell_fallback_cannot_reach_the_archive(monkeypatch):
    processor = ParallelProcessor()
    monkeypatch.setattr(processor, "_create_batch_tasks", Mock(return_value=[object()]))
    file_task = SimpleNamespace(filename="english.yml", texts_to_translate=["Source"])
    good_file = SimpleNamespace(filename="other.yml", texts_to_translate=["Other"])
    batch = SimpleNamespace(failed=False, fell_back_to_source=True)
    good_batch = SimpleNamespace(failed=False, fell_back_to_source=False, translated_texts=["Altro"])
    monkeypatch.setattr(processor, "_process_batches_parallel", Mock(
        return_value=({("english.yml", 0): batch, ("other.yml", 0): good_batch}, []),
    ))
    results, _ = processor.process_files_parallel([file_task, good_file], Mock(), skip_source_fallback=True)
    assert results == {"other.yml": ["Altro"]}


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["same_name", "write_failure", "write_failure_all", "repair_failure"])
async def test_incremental_output_and_task_report_stay_consistent(tmp_path, monkeypatch, case):
    source = tmp_path / "source"
    files = [SOURCE]
    if case in {"same_name", "write_failure"}:
        files.append(f"second/{SOURCE}")
    for index, name in enumerate(files):
        path = source / name
        path.parent.mkdir(parents=True)
        path.write_text(f'l_english:\n title{index}:0 "Source {index}"\n', encoding="utf-8-sig")
    metadata = source / ".metadata" / "metadata.json"
    metadata.parent.mkdir()
    metadata.write_text('{"id":"fixture","supported_game_version":"1.15.*"}', encoding="utf-8")
    out = tmp_path / "output"
    monkeypatch.setattr(incremental_package_service, "DEST_DIR", str(out))
    monkeypatch.setattr(update_translate, "DEST_DIR", str(out))
    monkeypatch.setattr(update_translate.project_manager, "get_project", AsyncMock(
        return_value={"name": "Fixture", "source_path": str(source)}))
    monkeypatch.setattr(update_translate.project_manager, "add_translation_path", AsyncMock())
    monkeypatch.setattr(update_translate.project_manager, "log_history_event", AsyncMock())
    monkeypatch.setattr(IncrementalArchiveService, "get_language_entries", lambda *a, **kw: [])
    monkeypatch.setattr(IncrementalArchiveService, "get_language_baseline", lambda *a, **kw: None)
    persist = Mock(return_value=7)
    monkeypatch.setattr(IncrementalArchiveService, "archive_language_result", persist)

    def translate(batch):
        batch.translated_texts = [text.replace("Source", "Target") for text in batch.texts]
        return batch

    monkeypatch.setattr(update_translate, "handler_for_selection", lambda *args: None)
    monkeypatch.setattr(incremental_translation_service, "handler_for_selection",
                        lambda *args: SimpleNamespace(client=object(), translate_batch=translate))
    workshop = AsyncMock(side_effect=RuntimeError("repair unavailable"))
    monkeypatch.setattr(update_translate, "run_embedded_workshop", workshop)
    is_shell = case == "same_name"
    args = dict(project_id="fixture", target_lang_infos=[SHELL if is_shell else LANGUAGE_BY_CODE["zh-CN"]],
                source_lang_info=LANGUAGE_BY_CODE["en"], game_profile=GAME_PROFILES_BY_ID["victoria3"],
                translation_context_mode="none", use_resume=False,
                embedded_workshop={"enabled": case == "repair_failure"})

    if case == "write_failure_all":
        monkeypatch.setattr("scripts.core.services.incremental_build_service.rebuild_and_write_file",
                            Mock(side_effect=PermissionError("disk unavailable")))
        with pytest.raises(RuntimeError, match="No localization files were written"):
            await update_translate.run_incremental_update(**args)
        persist.assert_called_once()
        assert persist.call_args.kwargs["target_lang_code"] == "zh-CN"
        assert persist.call_args.kwargs["archive_results"] == {SOURCE: ["Target 0"]}
        update_translate.project_manager.log_history_event.assert_not_awaited()
        update_translate.project_manager.add_translation_path.assert_not_awaited()
        workshop.assert_not_awaited()
        assert not list(out.rglob("*.yml"))
        return
    if case == "write_failure":
        from scripts.core.services import incremental_build_service
        real_write = incremental_build_service.rebuild_and_write_file

        def flaky_write(**kwargs):
            if "second" in Path(kwargs["dest_dir"]).parts:
                raise PermissionError("disk unavailable")
            return real_write(**kwargs)

        monkeypatch.setattr(incremental_build_service, "rebuild_and_write_file", flaky_write)
        result = await update_translate.run_incremental_update(**args)
        assert result["status"] == "success"
        failed = [w for w in result["warnings"] if w.get("code") == "incremental_output_write_failed"]
        assert [w["filename"] for w in failed] == [f"second/{SOURCE}"]
        assert len(list(out.rglob("*.yml"))) == 1
        # The failed file keeps its paid translations so the next run can rebuild it.
        assert persist.call_args.kwargs["archive_results"][f"second/{SOURCE}"] == ["Target 1"]
        return

    result = await update_translate.run_incremental_update(**args)
    assert result["status"] == "success"
    if is_shell:
        assert result["warning_count"] == 0
        for index, name in enumerate(files):
            assert f'"Target {index}"' in (Path(result["output_dir"]) / name).read_text(encoding="utf-8-sig")
            assert persist.call_args.kwargs["archive_results"][name] == [f"Target {index}"]
    else:
        workshop.assert_awaited_once()
        assert len(list(out.rglob("*.yml"))) == 1
        result["source_advancement"] = None
        task_result = build_incremental_task_result("fixture", result, [], [], result["summary"])
        assert task_result["metadata"]["warning_count"] == 1
        assert task_result["metadata"]["warning_codes"] == ["incremental_embedded_workshop_failed"]
        assert result["workshop_issue_exports"][0]["embedded_workshop"]["status"] == "failed"
