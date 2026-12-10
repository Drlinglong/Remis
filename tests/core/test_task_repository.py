from datetime import datetime, timedelta, timezone
import sqlite3

import pytest

from scripts.core.db_migrations import migrate_main_database
from scripts.core.repositories.task_repository import TaskRepository
from scripts.shared import task_state


def test_task_ledger_survives_memory_reset_with_ordered_events(tmp_path):
    db_path = tmp_path / "task-ledger.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))
    previous_tasks = dict(task_state.tasks)

    try:
        task_state.tasks.clear()
        task_state.configure_repository(repository)
        task_state.create_task(
            "task-persisted",
            status="queued",
            log_message="Queued",
            fields={
                "kind": "initial_translation",
                "project_id": "project-that-may-no-longer-exist",
                "title": "Initial translation",
            },
        )
        task_state.update_task(
            "task-persisted",
            status="running",
            append_log="Started",
        )
        task_state.update_task(
            "task-persisted",
            status="completed",
            append_log="Completed",
        )

        task_state.tasks.clear()
        task_state.configure_repository(repository, hydrate=True)

        restored = task_state.get_task("task-persisted")
        assert restored["status"] == "completed"
        assert restored["started_at"]
        assert restored["finished_at"]
        assert restored["log"] == ["Queued", "Started", "Completed"]
        assert restored["blocking"] is False
        assert "source_route" not in restored
        assert [event["message"] for event in task_state.get_task_events("task-persisted")] == [
            "Queued",
            "Started",
            "Completed",
        ]
    finally:
        task_state.configure_repository(None)
        task_state.tasks.clear()
        task_state.tasks.update(previous_tasks)


def test_task_page_filters_counts_and_paginates_without_loading_events(tmp_path, monkeypatch):
    db_path = tmp_path / "task-page.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))

    for index in range(205):
        timestamp = f"2026-07-22T{index // 60:02d}:{index % 60:02d}:00Z"
        repository.save_task({
            "task_id": f"completed-{index:03d}",
            "kind": "translation",
            "title": f"Completed {index}",
            "status": "completed",
            "created_at": timestamp,
            "updated_at": timestamp,
        }, event={"message": f"Completed event {index}", "timestamp": timestamp})
    repository.save_task({
        "task_id": "running-older-than-history",
        "kind": "translation",
        "title": "Still running",
        "status": "running",
        "created_at": "2026-07-21T00:00:00Z",
        "updated_at": "2026-07-21T00:00:00Z",
    }, event={"message": "Running event", "timestamp": "2026-07-21T00:00:00Z"})

    monkeypatch.setattr(
        repository,
        "list_events",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("summary pagination must not load task events")
        ),
    )

    active_page = repository.query_task_page(
        statuses={"running"},
        limit=200,
    )
    assert active_page["total_count"] == 1
    assert active_page["active_count"] == 1
    assert active_page["attention_count"] == 0
    assert [task["task_id"] for task in active_page["tasks"]] == [
        "running-older-than-history",
    ]
    assert "log" not in active_page["tasks"][0]

    history_page = repository.query_task_page(offset=200, limit=10)
    assert history_page["total_count"] == 206
    assert len(history_page["tasks"]) == 6


def test_task_page_can_exclude_child_tasks_from_rows_and_global_counts(tmp_path):
    db_path = tmp_path / "task-parent-filter.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))
    timestamp = "2026-07-26T12:00:00Z"
    repository.save_task({
        "task_id": "parent",
        "kind": "agent_workshop",
        "title": "Format Repair",
        "status": "running",
        "created_at": timestamp,
        "updated_at": timestamp,
    })
    repository.save_task({
        "task_id": "parent:batch:1",
        "kind": "agent_workshop_batch",
        "parent_task_id": "parent",
        "title": "Batch 1",
        "status": "failed",
        "created_at": timestamp,
        "updated_at": timestamp,
    })

    top_level = repository.query_task_page(include_children=False)
    complete_ledger = repository.query_task_page(include_children=True)

    assert [task["task_id"] for task in top_level["tasks"]] == ["parent"]
    assert top_level["total_count"] == 1
    assert top_level["active_count"] == 1
    assert top_level["attention_count"] == 0
    assert {task["task_id"] for task in complete_ledger["tasks"]} == {
        "parent",
        "parent:batch:1",
    }
    assert complete_ledger["total_count"] == 2
    assert complete_ledger["attention_count"] == 1


def test_task_events_default_to_user_audience_and_can_include_diagnostics(tmp_path):
    db_path = tmp_path / "task-events.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))
    previous_tasks = dict(task_state.tasks)
    try:
        task_state.tasks.clear()
        task_state.configure_repository(repository)
        task_state.create_task(
            "task-with-diagnostics",
            status="running",
            log_message="Translation started.",
        )
        task_state.append_task_event(
            "task-with-diagnostics",
            "worker=2 batch=4 response_time_ms=850",
            audience="diagnostic",
            level="debug",
            metadata={"worker": 2, "batch": 4},
        )

        user_events = task_state.get_task_events("task-with-diagnostics")
        all_events = task_state.get_task_events(
            "task-with-diagnostics",
            include_diagnostics=True,
        )

        assert [event["message"] for event in user_events] == ["Translation started."]
        assert [event["audience"] for event in all_events] == ["user", "diagnostic"]
        assert all_events[1]["metadata"] == {"worker": 2, "batch": 4}
    finally:
        task_state.configure_repository(None)
        task_state.tasks.clear()
        task_state.tasks.update(previous_tasks)


def test_progress_event_uses_explicit_logging_level(tmp_path):
    db_path = tmp_path / "task-event-level.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))
    previous_tasks = dict(task_state.tasks)
    try:
        task_state.tasks.clear()
        task_state.configure_repository(repository)
        task_state.create_task("task-level", status="running")

        task_state.update_progress(
            "task-level",
            log_message="Final file format validation found 0 error(s).",
            event_level="info",
        )

        events = task_state.get_task_events("task-level")
        assert events[-1]["level"] == "info"
    finally:
        task_state.configure_repository(None)
        task_state.tasks.clear()
        task_state.tasks.update(previous_tasks)


def test_hydration_interrupts_orphaned_translation_and_non_resumable_tasks(tmp_path):
    db_path = tmp_path / "task-recovery.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))
    previous_tasks = dict(task_state.tasks)
    try:
        task_state.tasks.clear()
        repository.save_task({
            "task_id": "workshop-running",
            "kind": "agent_workshop",
            "title": "Agent Workshop repair",
            "status": "processing",
            "created_at": "2026-07-24T00:00:00Z",
            "updated_at": "2026-07-24T00:01:00Z",
            "checkpoint": {
                "available": False,
                "resume_supported": False,
                "stage": "repairing",
            },
        })
        repository.save_task({
            "task_id": "translation-running",
            "kind": "translation",
            "title": "Translation",
            "status": "processing",
            "created_at": "2026-07-24T00:00:00Z",
            "updated_at": "2026-07-24T00:01:00Z",
        })
        repository.save_task({
            "task_id": "context-running",
            "kind": "neologism_mining",
            "title": "Context analysis",
            "status": "running",
            "created_at": "2026-07-24T00:00:00Z",
            "updated_at": "2026-07-24T00:01:00Z",
        })

        task_state.configure_repository(repository, hydrate=True, replace=True)

        workshop = task_state.get_task("workshop-running")
        translation = task_state.get_task("translation-running")
        context = task_state.get_task("context-running")
        assert workshop["status"] == "interrupted"
        assert workshop["checkpoint"]["stage"] == "interrupted"
        assert workshop["finished_at"]
        assert translation["status"] == "interrupted"
        assert translation["finished_at"]
        assert context["status"] == "interrupted"
        assert context["attention_reason"] == (
            "This context-analysis task cannot resume automatically. Start it again."
        )
        assert task_state.get_task_events("workshop-running")[0]["event_type"] == "recovery_interrupted"
        assert task_state.get_task_events("translation-running")[0]["event_type"] == "recovery_interrupted"
        assert task_state.get_task_events("context-running")[0]["event_type"] == "recovery_interrupted"
    finally:
        task_state.configure_repository(None)
        task_state.tasks.clear()
        task_state.tasks.update(previous_tasks)


@pytest.mark.parametrize("kind", [
    "glossary_merge", "glossary_health_check", "model_arena", "model_arena_retry", "agent_workshop_scan",
])
def test_hydration_releases_dedupe_for_interrupted_worker(tmp_path, monkeypatch, kind):
    db = str(tmp_path / "tasks.sqlite")
    migrate_main_database(db)
    repo = TaskRepository(db)
    monkeypatch.setattr(task_state, "tasks", {})
    try:
        task_state.configure_repository(repo)
        task_state.create_task("task", status="queued", fields={"kind": kind}, dedupe_key="operation")
        task_state.configure_repository(TaskRepository(db), hydrate=True, replace=True)
        assert repo.get_task("task")["status"] == "interrupted"
        assert task_state.find_active_task_by_dedupe_key("operation") is None
    finally:
        task_state.configure_repository(None)


def test_hydration_continues_after_one_translation_cannot_be_saved(tmp_path, monkeypatch):
    db = str(tmp_path / "tasks.sqlite")
    migrate_main_database(db)
    repo = TaskRepository(db)
    monkeypatch.setattr(task_state, "tasks", {})
    try:
        task_state.configure_repository(repo)
        for task_id, kind in [("first", "translation"), ("second", "incremental_translation")]:
            task_state.create_task(task_id, status="processing", fields={"kind": kind})
        first, second = [task["task_id"] for task in repo.list_tasks(statuses={"processing"})]
        save_task = repo.save_task

        def fail_first(task, **kwargs):
            if task["task_id"] == first:
                raise sqlite3.OperationalError("fixture write unavailable")
            return save_task(task, **kwargs)

        monkeypatch.setattr(repo, "save_task", fail_first)
        task_state.configure_repository(repo, hydrate=True, replace=True)
        assert repo.get_task(first)["status"] == "processing"
        assert repo.get_task(second)["status"] == "interrupted"
    finally:
        task_state.configure_repository(None)


def test_hydration_interrupts_persisted_reference_maintenance_and_releases_dedupe(tmp_path):
    db_path = tmp_path / "reference-task-recovery.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))
    previous_tasks = dict(task_state.tasks)
    try:
        task_state.tasks.clear()
        for task_id, status in (("reference-queued", "queued"), ("reference-running", "running")):
            repository.save_task({
                "task_id": task_id,
                "kind": "reference_library_maintenance",
                "title": "Official reference library maintenance",
                "status": status,
                "dedupe_key": "reference-library-maintenance",
                "created_at": "2026-07-24T00:00:00Z",
                "updated_at": "2026-07-24T00:01:00Z",
                "progress": {"stage": "indexing"},
            })

        task_state.configure_repository(repository, hydrate=True, replace=True)

        recovered = [task_state.get_task(task_id) for task_id in ("reference-queued", "reference-running")]
        assert all(task["status"] == "interrupted" for task in recovered)
        assert all(task["finished_at"] for task in recovered)
        assert all(task["progress"]["stage"] == "Interrupted" for task in recovered)
        assert task_state.find_active_task_by_dedupe_key("reference-library-maintenance") is None
        assert all(
            repository.get_task(task_id)["status"] == "interrupted"
            for task_id in ("reference-queued", "reference-running")
        )
        assert task_state.get_task_events("reference-running")[0]["event_type"] == "recovery_interrupted"
    finally:
        task_state.configure_repository(None)
        task_state.tasks.clear()
        task_state.tasks.update(previous_tasks)


def test_hydration_ignores_unowned_checkpoint_hint_and_releases_dedupe(tmp_path):
    db_path = tmp_path / "initial-translation-recovery.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))
    previous_tasks = dict(task_state.tasks)
    checkpoint = {
        "available": True,
        "resume_supported": True,
        "stage": "Translating",
        "cursor": "localization/events_l_english.yml",
        "metadata": {"completed": 2, "total": 5},
    }
    statuses = sorted(task_state.ACTIVE_TASK_STATUSES)
    try:
        task_state.tasks.clear()
        for status in statuses:
            repository.save_task({
                "task_id": f"translation-{status}",
                "kind": "initial_translation",
                "title": "Initial translation",
                "status": status,
                "dedupe_key": f"project_translation_write:project-212-{status}",
                "created_at": "2026-08-31T00:00:00Z",
                "updated_at": "2026-08-31T00:01:00Z",
                "progress": {"stage": "Translating"},
                "checkpoint": checkpoint,
            })

        task_state.configure_repository(repository, hydrate=True, replace=True)

        for status in statuses:
            task_id = f"translation-{status}"
            recovered = task_state.get_task(task_id)
            assert recovered["status"] == "interrupted"
            assert recovered["checkpoint"] == {}
            assert recovered["progress"]["stage"] == "Interrupted"
            assert recovered["finished_at"]
            assert "Start a new translation" in recovered["attention_reason"]
            assert repository.get_task(task_id)["status"] == "interrupted"

        dedupe_key = "project_translation_write:project-212-processing"
        assert task_state.find_active_task_by_dedupe_key(dedupe_key) is None

        replacement = task_state.create_task(
            "translation-restarted",
            status="pending",
            fields={"kind": "initial_translation"},
            dedupe_key=dedupe_key,
            reject_duplicate=True,
        )
        assert replacement["status"] == "pending"
        assert task_state.get_task_events("translation-processing")[0]["event_type"] == "recovery_interrupted"
    finally:
        task_state.configure_repository(None)
        task_state.tasks.clear()
        task_state.tasks.update(previous_tasks)


def test_retention_prunes_only_old_or_excess_terminal_tasks_and_cascades_events(tmp_path):
    db_path = tmp_path / "task-retention.sqlite"
    migrate_main_database(str(db_path))
    repository = TaskRepository(str(db_path))
    now = datetime(2026, 7, 24, tzinfo=timezone.utc)

    for index in range(2):
        timestamp = (now - timedelta(days=index)).isoformat()
        repository.save_task({
            "task_id": f"recent-{index}",
            "status": "completed",
            "title": "Recent task",
            "created_at": timestamp,
            "updated_at": timestamp,
            "finished_at": timestamp,
        }, event={"timestamp": timestamp, "message": "recent"})
    for index in range(4):
        timestamp = (now - timedelta(days=400 + index)).isoformat()
        repository.save_task({
            "task_id": f"old-{index}",
            "status": "failed",
            "title": "Old task",
            "created_at": timestamp,
            "updated_at": timestamp,
            "finished_at": timestamp,
        }, event={"timestamp": timestamp, "message": "old"})
    active_timestamp = (now - timedelta(days=500)).isoformat()
    repository.save_task({
        "task_id": "active-old",
        "status": "running",
        "title": "Active task",
        "created_at": active_timestamp,
        "updated_at": active_timestamp,
    }, event={"timestamp": active_timestamp, "message": "active"})

    result = repository.prune_terminal_tasks(
        retention_days=30,
        max_terminal_tasks=3,
        min_terminal_tasks=1,
        now=now,
    )

    assert result == {
        "terminal_tasks_before": 6,
        "tasks_deleted": 4,
        "terminal_tasks_after": 2,
    }
    assert repository.get_task("recent-0") is not None
    assert repository.get_task("recent-1") is not None
    assert repository.get_task("old-0") is None
    assert repository.get_task("active-old") is not None
    with repository._connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM task_events WHERE task_id LIKE 'old-%'"
        ).fetchone()[0] == 0
