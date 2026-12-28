import logging
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from types import SimpleNamespace

from scripts.core.services.initial_translation_progress_service import (
    LanguageRunState,
    build_progress_emitter,
    progress_log_bridge,
)
from scripts.core.services.translation_progress_callback import build_translation_progress_callback
from scripts.shared import task_state


def test_failed_progress_write_does_not_feed_back_into_task_log(monkeypatch, caplog):
    task_id = "locked-progress"
    monkeypatch.setattr(task_state, "tasks", {})
    task_state.create_task(task_id)
    writes = []

    def fail_save(task, *, event):
        writes.append(event["message"])
        if len(writes) <= 3:
            raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(
        task_state, "_repository", SimpleNamespace(save_task=fail_save, list_events=lambda *args, **kwargs: []),
    )
    update_progress = build_progress_emitter(
        build_translation_progress_callback(task_id, use_resume=False),
        LanguageRunState(),
        total_batches=10,
    )

    with caplog.at_level(logging.INFO), progress_log_bridge(update_progress):
        logging.info("translation log")
        update_progress(log_message="explicit progress update")
        logging.warning("next translation log")

    assert len(writes) == 3
    assert writes[0].endswith("translation log")
    assert writes[1] == "explicit progress update"
    assert writes[2].endswith("next translation log")
    assert "Failed to persist task locked-progress: database is locked" in caplog.text


def test_progress_bridge_routes_only_logs_from_its_translation_context(caplog):
    first, second = [], []

    def run_second_bridge():
        with progress_log_bridge(lambda **payload: second.append(payload["log_message"])):
            logging.warning("second translation")

    root_logger = logging.getLogger()
    original_handlers = root_logger.handlers[:]
    with ThreadPoolExecutor(max_workers=2) as executor:
        with progress_log_bridge(lambda **payload: first.append(payload["log_message"])):
            executor.submit(run_second_bridge).result(timeout=5)
            executor.submit(logging.warning, "unrelated worker").result(timeout=5)
            executor.submit(copy_context().run, logging.warning, "first translation worker").result(
                timeout=5,
            )
            logging.warning("first translation owner")
        executor.submit(logging.warning, "worker after exit").result(timeout=5)

    assert root_logger.handlers == original_handlers
    assert [message.rsplit(" - ", 1)[1] for message in first] == [
        "first translation worker",
        "first translation owner",
    ]
    assert [message.rsplit(" - ", 1)[1] for message in second] == ["second translation"]
    assert "unrelated worker" in caplog.text
