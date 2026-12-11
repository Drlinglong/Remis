import os

import pytest

from scripts.core.services import initial_translation_postprocess_service as postprocess_service


class FakeTracker:
    def __init__(self):
        self.attached = False
        self.saved = False

    def save_proofreading_progress(self):
        self.saved = True


def test_run_post_processing_updates_progress_and_attaches_results(monkeypatch, tmp_path):
    import scripts.core.post_processing_manager as post_processing_module

    progress_events = []
    tracker = FakeTracker()

    class FakePostProcessingManager:
        def __init__(self, game_profile, output_folder_path, source_root):
            self.game_profile = game_profile
            self.output_folder_path = output_folder_path
            self.source_root = source_root

        def run_validation(self, target_lang, source_lang, dynamic_valid_tags=None):
            assert target_lang["code"] == "zh-CN"
            assert source_lang["code"] == "en"
            assert dynamic_valid_tags == ["custom_tag"]
            return True

        def get_validation_stats(self):
            return {"total_errors": 2, "total_warnings": 3}

        def attach_results_to_proofreading_tracker(self, proofreading_tracker):
            proofreading_tracker.attached = True

    monkeypatch.setattr(postprocess_service, "DEST_DIR", str(tmp_path / "dest"))
    monkeypatch.setattr(post_processing_module, "PostProcessingManager", FakePostProcessingManager)

    postprocess_service.run_post_processing(
        mod_name="MyMod",
        game_profile={"id": "vic3"},
        target_lang={"code": "zh-CN"},
        source_lang={"code": "en"},
        output_folder_name="zh-CN-MyMod",
        proofreading_tracker=tracker,
        update_progress_callback=lambda **payload: progress_events.append(payload),
        source_root=str(tmp_path / "source" / "MyMod"),
        dynamic_valid_tags=["custom_tag"],
    )

    assert tracker.attached is True
    assert progress_events == [
        {
            "log_message": (
                "Final file format validation completed. Found 5 format issue(s): "
                "2 error(s), 3 warning(s)."
            ),
            "format_issues_override": 5,
        }
    ]


def test_finalize_language_run_resolves_tags_and_saves_tracker(monkeypatch, tmp_path):
    tracker = FakeTracker()
    run_calls = []
    source_root = str(tmp_path / "source" / "MyMod")

    monkeypatch.setattr(postprocess_service, "SOURCE_DIR", str(tmp_path / "source"))
    monkeypatch.setattr(postprocess_service, "resolve_dynamic_valid_tags", lambda game_profile, root: ["tag_a"])
    monkeypatch.setattr(
        postprocess_service,
        "run_post_processing",
        lambda *args, **kwargs: run_calls.append((args, kwargs)),
    )

    dynamic_tags = postprocess_service.finalize_language_run(
        mod_name="MyMod",
        game_profile={"id": "vic3"},
        target_lang={"code": "zh-CN"},
        source_lang={"code": "en"},
        output_folder_name="zh-CN-MyMod",
        proofreading_tracker=tracker,
        update_progress_callback=None,
        override_path=source_root,
    )

    assert dynamic_tags == ["tag_a"]
    assert tracker.saved is True
    assert run_calls[0][1]["source_root"] == source_root
    assert run_calls[0][1]["dynamic_valid_tags"] == ["tag_a"]
    assert run_calls[0][0][0] == "MyMod"
    assert run_calls[0][0][4] == "zh-CN-MyMod"


def test_run_post_processing_reports_incomplete_validation_without_failing(
    monkeypatch,
    tmp_path,
):
    import scripts.core.post_processing_manager as post_processing_module

    class FailedPostProcessingManager:
        def __init__(self, *_args, **_kwargs):
            pass

        found_output = True
        validation_failures = 1

        def run_validation(self, *_args, **_kwargs):
            return False

        def get_validation_stats(self):
            return {"total_errors": 1, "total_warnings": 0}

        def attach_results_to_proofreading_tracker(self, tracker):
            tracker.attached = True

    monkeypatch.setattr(post_processing_module, "PostProcessingManager", FailedPostProcessingManager)
    monkeypatch.setattr(postprocess_service, "DEST_DIR", str(tmp_path / "dest"))
    events = []
    tracker = FakeTracker()
    postprocess_service.run_post_processing(
        mod_name="MyMod",
        game_profile={"id": "vic3"},
        target_lang={"code": "zh-CN"},
        source_lang={"code": "en"},
        output_folder_name="zh-CN-MyMod",
        proofreading_tracker=tracker,
        update_progress_callback=lambda **event: events.append(event),
    )
    assert "format validation failed" in events[0]["log_message"]
    assert tracker.attached is True


def test_finalize_language_run_does_not_save_progress_after_validation_failure(
    monkeypatch,
    tmp_path,
):
    tracker = FakeTracker()
    monkeypatch.setattr(postprocess_service, "SOURCE_DIR", str(tmp_path / "source"))
    monkeypatch.setattr(postprocess_service, "resolve_dynamic_valid_tags", lambda *_args: [])
    monkeypatch.setattr(
        postprocess_service,
        "run_post_processing",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            postprocess_service.PostProcessingValidationError("validator unavailable")
        ),
    )

    with pytest.raises(postprocess_service.PostProcessingValidationError):
        postprocess_service.finalize_language_run(
            "MyMod",
            {"id": "vic3"},
            {"code": "zh-CN"},
            {"code": "en"},
            "zh-CN-MyMod",
            tracker,
            None,
        )

    assert tracker.saved is False


def test_real_empty_output_validation_does_not_mark_progress_completed(monkeypatch, tmp_path):
    monkeypatch.setattr(postprocess_service, "DEST_DIR", str(tmp_path))
    events = []
    tracker = FakeTracker()
    with pytest.raises(postprocess_service.PostProcessingValidationError):
        postprocess_service.run_post_processing(
            "Mod", {"id": "vic3"},
            {"code": "zh-CN", "key": "l_simp_chinese"},
            {"code": "en", "key": "l_english"},
            "missing-output", tracker,
            update_progress_callback=lambda **event: events.append(event),
        )
    assert events == []
    assert tracker.attached is False


def test_real_malformed_output_is_delivered_with_a_format_failure(monkeypatch, tmp_path):
    path = tmp_path / "dest/output/localization/english/demo_l_english.yml"
    path.parent.mkdir(parents=True)
    path.write_text('l_english:\n good:0 "Good"\n broken:0 "unterminated\n', encoding="utf-8-sig")
    monkeypatch.setattr(postprocess_service, "DEST_DIR", str(tmp_path / "dest"))
    tracker = FakeTracker()
    tracker.attach_validation_results = lambda *_a, **_k: None
    postprocess_service.finalize_language_run(
        "Demo", {"id": "stellaris"}, {"code": "en", "key": "l_english"},
        {"code": "en"}, "output", tracker, None, override_path=str(tmp_path / "source"),
    )
    assert tracker.saved is True


def test_unreadable_validation_file_fails_scan_without_poisoning_next_scan(monkeypatch, tmp_path):
    from scripts.core import post_processing_manager as module

    file = tmp_path / "l_english.yml"
    file.write_text("l_english:\n", encoding="utf8")
    manager = module.PostProcessingManager({"id": "victoria3"}, str(tmp_path))
    monkeypatch.setattr(manager, "_scan_translated_files", lambda *_: [str(file)])
    monkeypatch.setattr(manager, "_log_validation_summary", lambda: None)
    monkeypatch.setattr(manager, "_generate_validation_report", lambda *_: None)
    monkeypatch.setattr(manager, "_load_source_entries", lambda *_: {})

    def failed_parse(_path):
        raise OSError("cannot read validation input")

    monkeypatch.setattr(module, "read_validation_entries", failed_parse)
    assert manager.run_validation({"code": "en"}, {"code": "en"}) is False
    assert manager.validation_results[str(file)][0].code == "file_validation_failed"
    assert manager.total_errors == 1
    monkeypatch.setattr(module, "read_validation_entries", lambda _path: ([], []))
    assert manager.run_validation({"code": "en"}, {"code": "en"}) is True
    assert manager.total_errors == 0
    assert not manager.validation_results
