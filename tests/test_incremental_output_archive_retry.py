"""Offline Paradox output failure tests with a real, reopened SQLite archive."""
from collections import Counter
import subprocess
import sys
from pathlib import Path
from textwrap import dedent
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call

import pytest

from scripts.app_settings import GAME_PROFILES_BY_ID, LANGUAGE_BY_CODE
from scripts.core import archive_manager as archive_module
from scripts.core.archive_result_persistence import ArchivePersistenceError
from scripts.core.services import incremental_build_service, incremental_package_service
from scripts.core.services import incremental_translation_service
from scripts.core.services.incremental_archive_service import IncrementalArchiveService
from scripts.workflows import update_translate


def retry_in_fresh_process(db, source, out):
    code = dedent("""        import asyncio
        import sys
        from unittest.mock import AsyncMock, Mock, call

        from scripts.app_settings import GAME_PROFILES_BY_ID, LANGUAGE_BY_CODE
        from scripts.core import archive_manager as archive_module
        from scripts.core.services import incremental_package_service, incremental_translation_service
        from scripts.core.services.incremental_archive_service import IncrementalArchiveService
        from scripts.workflows import update_translate

        db, source, out = sys.argv[1:]
        archive_module.MODS_CACHE_DB_PATH = db
        incremental_package_service.DEST_DIR = update_translate.DEST_DIR = out
        update_translate.project_manager.get_project = AsyncMock(return_value={
            "name": "Archive retry fixture", "source_path": source,
            "game_id": "victoria3", "source_language": "en",
        })
        update_translate.project_manager.log_history_event = AsyncMock()
        update_translate.project_manager.add_translation_path = AsyncMock()
        handler = Mock(side_effect=AssertionError("Retry must not create a model handler"))
        incremental_translation_service.handler_for_selection = handler
        update_translate.handler_for_selection = Mock(return_value=None)
        archive = archive_module.ArchiveManager()
        assert archive.initialize_database()
        update_translate.IncrementalArchiveService = lambda: IncrementalArchiveService(archive)
        try:
            result = asyncio.run(update_translate.run_incremental_update(
                project_id="archive-retry", target_lang_infos=[LANGUAGE_BY_CODE["zh-CN"]],
                source_lang_info=LANGUAGE_BY_CODE["en"], game_profile=GAME_PROFILES_BY_ID["victoria3"],
                translation_context_mode="none", use_resume=False, concurrency_limit=1,
            ))
            assert result["status"] == "success" and not result["warnings"], result
            handler.assert_not_called()
        finally:
            archive.close()
        """)
    subprocess.run([sys.executable, "-c", code, str(db), str(source), str(out)],
                   check=True, capture_output=True, text=True, timeout=60)

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "file_count,languages,failed_lang,partial",
    [
        pytest.param(1, ("zh-CN",), "zh-CN", False, id="single-file-all-failed"),
        pytest.param(2, ("zh-CN",), "zh-CN", True, id="partial-failure"),
        pytest.param(2, ("zh-CN",), "zh-CN", False, id="all-files-failed"),
        pytest.param(2, ("zh-CN", "fr"), "zh-CN", False, id="first-language-failed"),
        pytest.param(2, ("zh-CN", "fr"), "fr", False, id="last-language-failed"),
    ],
)
async def test_output_failure_preserves_archive_across_restart_and_retry(
    tmp_path, monkeypatch, file_count, languages, failed_lang, partial,
):
    source = tmp_path / "source"
    loc = source / "localization" / "english"
    loc.mkdir(parents=True)
    filenames = [f"file_{i}_l_english.yml" for i in range(file_count)]
    texts = [f"Source {i}" for i in range(file_count)]
    for i, filename in enumerate(filenames):
        (loc / filename).write_text(
            f'l_english:\n title{i}:0 "{texts[i]}"\n', encoding="utf-8-sig",
        )
    (source / ".metadata").mkdir()
    (source / ".metadata" / "metadata.json").write_text(
        '{"id":"fixture","supported_game_version":"1.15.*"}', encoding="utf-8",
    )
    out = tmp_path / "output"
    monkeypatch.setattr(incremental_package_service, "DEST_DIR", str(out))
    monkeypatch.setattr(update_translate, "DEST_DIR", str(out))
    monkeypatch.setattr(archive_module, "MODS_CACHE_DB_PATH", str(tmp_path / "archive.sqlite"))
    archive = archive_module.ArchiveManager()
    assert archive.initialize_database()
    monkeypatch.setattr(update_translate, "IncrementalArchiveService", lambda: IncrementalArchiveService(archive))
    monkeypatch.setattr(update_translate.project_manager, "get_project", AsyncMock(return_value={
        "name": "Archive retry fixture", "source_path": str(source),
        "game_id": "victoria3", "source_language": "en",
    }))
    history = AsyncMock()
    register_path = AsyncMock()
    monkeypatch.setattr(update_translate.project_manager, "log_history_event", history)
    monkeypatch.setattr(update_translate.project_manager, "add_translation_path", register_path)
    monkeypatch.setattr(update_translate, "handler_for_selection", lambda *args: None)
    submissions = []

    def translated(code, text):
        return f"{code} {text.replace('Source', 'Target')}"

    def translate_batch(batch):
        code = batch.file_task.target_lang["code"]
        submissions.extend((code, text) for text in batch.texts)
        batch.translated_texts = [translated(code, text) for text in batch.texts]
        return batch

    monkeypatch.setattr(incremental_translation_service, "handler_for_selection",
                        lambda *args: SimpleNamespace(client=object(), translate_batch=translate_batch))
    real_write = incremental_build_service.rebuild_and_write_file

    def flaky_write(**kwargs):
        if kwargs["target_lang"]["code"] == failed_lang and (
            not partial or kwargs["filename"] == filenames[0]
        ):
            raise PermissionError("injected output write failure")
        return real_write(**kwargs)

    monkeypatch.setattr(incremental_build_service, "rebuild_and_write_file", flaky_write)
    args = dict(project_id="archive-retry", target_lang_infos=[LANGUAGE_BY_CODE[c] for c in languages],
                source_lang_info=LANGUAGE_BY_CODE["en"], game_profile=GAME_PROFILES_BY_ID["victoria3"],
                translation_context_mode="none", use_resume=False, concurrency_limit=1)
    completed = languages if partial else languages[:languages.index(failed_lang)]
    attempted = languages if partial else languages[:languages.index(failed_lang) + 1]
    try:
        if partial:
            first = await update_translate.run_incremental_update(**args)
            assert first["status"] == "success"
            assert [w["code"] for w in first["warnings"]] == ["incremental_output_write_failed"]
        else:
            with pytest.raises(RuntimeError, match="No localization files were written"):
                await update_translate.run_incremental_update(**args)
        assert Counter(submissions) == Counter((code, text) for code in attempted for text in texts)
        assert [call.kwargs["metadata"]["target_lang"] for call in history.await_args_list] == list(completed)
        assert register_path.await_count == int(bool(completed))
        assert len(list(out.rglob("*.yml"))) == (file_count - 1 if partial else len(completed) * file_count)

        # A new manager must read committed translations, not an in-memory checkpoint.
        archive.close()
        archive = archive_module.ArchiveManager()
        assert archive.initialize_database()
        service = IncrementalArchiveService(archive)
        version_ids = {}
        for code in languages:
            entries = service.get_language_entries("archive-retry", code)
            persisted = {e["original"]: e["translation"] for e in entries if e["translation"] is not None}
            assert persisted == ({text: translated(code, text) for text in texts} if code in attempted else {})
            if code in attempted:
                version_ids[code] = service.get_language_baseline("archive-retry", code)["id"]

        if file_count == 1:
            fresh_output = tmp_path / "fresh-process-output"
            retry_in_fresh_process(tmp_path / "archive.sqlite", source, fresh_output)
            regenerated, = fresh_output.rglob("*.yml")
            assert '"zh-CN Target 0"' in regenerated.read_text(encoding="utf-8-sig")

        submissions.clear()
        monkeypatch.setattr(incremental_build_service, "rebuild_and_write_file", real_write)
        baselines = {code: service.get_language_baseline("archive-retry", code) for code in languages}
        select_version = Mock(wraps=archive._get_latest_version_row)
        monkeypatch.setattr(archive, "_get_latest_version_row", select_version)
        second = await update_translate.run_incremental_update(**args)
        assert second["status"] == "success"
        assert not second["warnings"]
        assert [call.kwargs["language"] for call in select_version.call_args_list
                if call.kwargs.get("require_translations")] == list(languages)
        assert [item["archive_baseline"] for item in second["telemetry"]["languages"]] == [
            {"language": code, "version_id": baseline["id"], "created_at": baseline["created_at"],
             "last_translation_at": baseline["last_translation_at"], "translated_count": baseline["translated_count"]}
            for code, baseline in baselines.items()
        ]
        assert Counter(submissions) == Counter((code, text) for code in languages if code not in attempted for text in texts)
        outputs = [p.read_text(encoding="utf-8-sig") for p in Path(second["output_dir"]).rglob("*.yml")]
        assert len(outputs) == file_count * len(languages)
        for code in languages:
            for text in texts:
                assert sum(f'"{translated(code, text)}"' in output for output in outputs) == 1
            entries = service.get_language_entries("archive-retry", code)
            assert {e["original"]: e["translation"] for e in entries} == {
                text: translated(code, text) for text in texts
            }
            if code in version_ids:
                assert service.get_language_baseline("archive-retry", code)["id"] == version_ids[code]
    finally:
        archive.close()


@pytest.mark.parametrize("code,written,issues,should_archive", [
    ("zh-CN", [], [{"code": "incremental_output_write_failed"}], True),
    ("zh-CN", ["out.yml"], [{"code": "incremental_output_write_failed"}], False),
    ("zh-CN", ["out.yml"], [], False),
    ("zh-CN", [], [], False),
    ("custom", [], [{"code": "shell_incremental_file_failed"}], False),
])
def test_early_archive_only_for_non_shell_empty_build(code, written, issues, should_archive):
    service = IncrementalArchiveService(Mock())
    service.archive_built_output = Mock(return_value=42)
    target = {"code": code}
    result = {"written_files": written, "warnings": issues}
    warnings = []
    service.archive_before_empty_output_failure("p", "name", target, result, warnings)
    if should_archive:
        service.archive_built_output.assert_called_once_with("p", "name", target, result, warnings)
    else:
        service.archive_built_output.assert_not_called()


@pytest.mark.parametrize("error", [None, ArchivePersistenceError("injected archive rejection")])
def test_empty_build_does_not_hide_archive_failure(error):
    service = IncrementalArchiveService(Mock())
    service.archive_built_output = Mock(return_value=None, side_effect=error)
    result = {"written_files": [], "warnings": [{"code": "incremental_output_write_failed"}]}
    with pytest.raises(ArchivePersistenceError, match="archive"):
        service.archive_before_empty_output_failure("p", "name", {"code": "zh-CN"}, result, [])


@pytest.mark.asyncio
@pytest.mark.parametrize("table,failed_lang,target_codes", [
    ("mod_identities", "zh-CN", ("zh-CN",)),
    ("source_versions", "zh-CN", ("zh-CN",)),
    ("translated_entries", "zh-CN", ("zh-CN",)),
    ("translated_entries", "zh-CN", ("zh-CN", "fr")),
    ("translated_entries", "fr", ("zh-CN", "fr", "de")),
])
async def test_archive_rejection_preserves_output_and_previous_language_baselines(
    monkeypatch, tmp_path, table, failed_lang, target_codes,
):
    source = tmp_path / "source"
    loc = source / "localization" / "english" / "demo_l_english.yml"
    loc.parent.mkdir(parents=True)
    loc.write_text('l_english:\n title:0 "Old"\n', encoding="utf-8-sig")
    db = tmp_path / "archive.sqlite"
    monkeypatch.setattr(archive_module, "MODS_CACHE_DB_PATH", str(db))
    monkeypatch.setattr(incremental_package_service, "DEST_DIR", str(tmp_path / "output"))
    archive = archive_module.ArchiveManager()
    assert archive.initialize_database()
    service = IncrementalArchiveService(archive)
    monkeypatch.setattr(update_translate, "IncrementalArchiveService", lambda: service)
    monkeypatch.setattr(update_translate.project_manager, "get_project", AsyncMock(return_value={
        "name": "Archive rejection", "source_path": str(source), "game_id": "victoria3",
    }))
    register = AsyncMock()
    history = AsyncMock()
    monkeypatch.setattr(update_translate.project_manager, "add_translation_path", register)
    monkeypatch.setattr(update_translate.project_manager, "log_history_event", history)
    monkeypatch.setattr(update_translate, "handler_for_selection", lambda *args: None)

    def translate_batch(batch):
        code = batch.file_task.target_lang["code"]
        batch.translated_texts = [f"{code} {text} translation" for text in batch.texts]
        return batch

    monkeypatch.setattr(incremental_translation_service, "handler_for_selection",
                        lambda *args: SimpleNamespace(client=object(), translate_batch=translate_batch))
    args = dict(project_id="project", target_lang_infos=[LANGUAGE_BY_CODE[code] for code in target_codes],
                source_lang_info=LANGUAGE_BY_CODE["en"], game_profile=GAME_PROFILES_BY_ID["victoria3"],
                translation_context_mode="none", use_resume=False, concurrency_limit=1)
    try:
        if table != "mod_identities":
            baseline = await update_translate.run_incremental_update(**args)
            assert baseline["status"] == "success"
            history.reset_mock()
            register.reset_mock()
        loc.write_text('l_english:\n title:0 "New"\n', encoding="utf-8-sig")
        condition = f"WHEN NEW.language_code = '{failed_lang}'" if table == "translated_entries" else ""
        archive.connection.execute(
            f"CREATE TRIGGER reject_archive BEFORE INSERT ON {table} {condition} "
            "BEGIN SELECT RAISE(ABORT, 'injected archive rejection'); END"
        )
        archive.connection.commit()

        result = await update_translate.run_incremental_update(**args)

        failed_index = target_codes.index(failed_lang)
        assert result["status"] == "error"
        assert result["code"] == "archive_write_failed"
        assert result["retryable"] is True
        assert result["target_lang"] == failed_lang
        assert result["warnings"][-1]["code"] == "archive_write_failed"
        assert result["output_dirs"] == [result["output_dir"]]
        output = Path(result["output_dir"])
        files = [p.read_text(encoding="utf-8-sig") for p in output.rglob("*.yml")]
        assert len(files) == failed_index + 1
        for code in target_codes[:failed_index + 1]:
            assert sum(f'"{code} New translation"' in content for content in files) == 1
        assert register.await_args_list == [call("project", str(output))] * (1 + bool(failed_index))
        assert [call.kwargs["metadata"]["target_lang"] for call in history.await_args_list] == list(
            target_codes[:failed_index]
        )
        exports = result["workshop_issue_exports"]
        assert [item["target_lang"] for item in exports] == list(target_codes[:failed_index + 1])
        assert all(item["source_version_id"] for item in exports[:-1])
        assert not exports[-1].get("source_version_id")
        if table != "mod_identities":
            for index, code in enumerate(target_codes):
                entries = service.get_language_entries("project", code)
                expected = "New" if index < failed_index else "Old"
                assert [entry["original"] for entry in entries] == [expected]

        archive.connection.execute("DROP TRIGGER reject_archive")
        archive.connection.commit()
        retry = await update_translate.run_incremental_update(**args)
        assert retry["status"] == "success"
        for code in target_codes:
            assert [e["original"] for e in service.get_language_entries("project", code)] == ["New"]
    finally:
        archive.close()
