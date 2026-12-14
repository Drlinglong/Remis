import json
from types import SimpleNamespace

from scripts.core.services.probably_stolen_incremental_cache import previous_values


def cache(tmp_path, values, source=None, name="accepted-key.json"):
    path = tmp_path / "previous" / "IncrementalUpdate_pl" / "probably-stolen-batch-diagnostics" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"source": source or ["你好。请存下号码。"], "translations": values}), encoding="utf-8")
    return path


def task():
    return SimpleNamespace(texts=["你好。请存下号码。"], terminology_constraints=[],
                           file_task=SimpleNamespace(target_lang={"code": "pl"}, output_folder_name="IncrementalUpdate_pl"))


def test_exact_context_cache_reuses_valid_entries(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.app_settings.DEST_DIR", str(tmp_path))
    cache(tmp_path, ["Cześć. Zapisz numer."])
    assert previous_values(task(), "key", "accepted") == ["Cześć. Zapisz numer."]
    assert previous_values(task(), "other-prompt-key", "accepted") is None


def test_cache_rechecks_source_and_completeness(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.app_settings.DEST_DIR", str(tmp_path))
    path = cache(tmp_path, ["Cześć, zapisz numer."])
    assert previous_values(task(), "key", "accepted") is None
    path.write_text(json.dumps({"source": ["different"], "translations": ["Cześć. Zapisz numer."]}), encoding="utf-8")
    assert previous_values(task(), "key", "accepted") is None


def test_partial_does_not_become_a_complete_batch(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.app_settings.DEST_DIR", str(tmp_path))
    cache(tmp_path, [None], name="partial-key.json")
    assert previous_values(task(), "key", "partial") == [None]
    assert previous_values(task(), "key", "accepted") is None


def test_normal_initial_job_does_not_search_incremental_cache(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.app_settings.DEST_DIR", str(tmp_path))
    cache(tmp_path, ["Cześć. Zapisz numer."])
    original = task()
    original.file_task.output_folder_name = "initial-job"
    assert previous_values(original, "key", "accepted") is None
