"""A pending async writer must be able to commit during translation admission."""

import asyncio
import sqlite3
from contextlib import closing, contextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import BackgroundTasks, HTTPException

from scripts.core.db_migrations import migrate_main_database
from scripts.core.repositories.task_repository import TaskRepository
from scripts.routers import projects
from scripts.schemas.project import IncrementalUpdateRequest
from scripts.shared import task_state


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    path = str(tmp_path / "tasks.sqlite")
    migrate_main_database(path)
    repo = TaskRepository(path)
    monkeypatch.setattr(task_state, "tasks", {})
    task_state.configure_repository(repo, hydrate=False)
    monkeypatch.setattr(projects, "resolve_runtime_or_400", lambda *_: None)
    monkeypatch.setattr(projects, "provider_task_fields", lambda *_: {})
    monkeypatch.setattr(projects.project_manager, "get_project", AsyncMock(return_value={"name": "Demo", "source_path": str(tmp_path)}))
    resolution = SimpleNamespace(requires_user_choice=False, effective_mode="none", warning=None)
    monkeypatch.setattr(projects.translation_context_readiness, "resolve_mode", AsyncMock(return_value=resolution))
    yield repo
    task_state.configure_repository(None)


@contextmanager
def pending_history_write(ledger, monkeypatch):
    loop = asyncio.get_running_loop()
    connect = ledger._connect
    save = ledger.save_task
    failures = []

    def bounded_connect():
        conn = connect()
        conn.execute("PRAGMA busy_timeout = 500")
        return conn

    monkeypatch.setattr(ledger, "_connect", bounded_connect)
    with closing(connect()) as writer:
        writer.execute("BEGIN IMMEDIATE")
        # As with an async history transaction, only the event loop can finish
        # this write. Queue its commit as soon as another writer arrives.
        def save_during_history(*args, **kwargs):
            loop.call_soon_threadsafe(writer.commit)
            try:
                return save(*args, **kwargs)
            except sqlite3.OperationalError as exc:
                failures.append(str(exc))
                raise

        monkeypatch.setattr(ledger, "save_task", save_during_history)
        yield
        assert not failures
        assert not writer.in_transaction


@pytest.mark.asyncio
async def test_incremental_admission_yields_to_pending_sqlite_commit(ledger, monkeypatch):
    with pending_history_write(ledger, monkeypatch):
        queued = BackgroundTasks()
        results = await asyncio.gather(*(
            projects.run_incremental_update(str(i), IncrementalUpdateRequest(), queued)
            for i in range(3)
        ))
        assert len(queued.tasks) == 3
        for i, result in enumerate(results):
            assert ledger.get_task(result["task_id"])["status"] == "pending"
            assert ledger.get_project_lock(str(i))["task_id"] == result["task_id"]


@pytest.mark.asyncio
async def test_failed_ledger_write_never_starts_paid_worker(ledger, monkeypatch):
    def unavailable(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(ledger, "save_task", unavailable)
    queued = BackgroundTasks()
    with pytest.raises(HTTPException) as error:
        await projects.run_incremental_update("demo", IncrementalUpdateRequest(), queued)
    assert error.value.status_code == 503
    assert not queued.tasks
    assert not task_state.tasks
    assert ledger.get_project_lock("demo") is None


@pytest.mark.asyncio
async def test_agent_binding_does_not_block_history_commit(ledger, monkeypatch, tmp_path):
    from scripts.core.agent_service import AgentRegistry
    from scripts.routers import agent

    registry = AgentRegistry(str(tmp_path / "registry.json"))
    monkeypatch.setattr(agent, "agent_registry", registry)
    plan = {"kind": "translation", "project_id": "demo", "dry_run": False, "execution_args": {}}
    monkeypatch.setattr(registry, "consume_plan", lambda *a, **kw: plan)
    monkeypatch.setattr(agent.project_manager, "log_history_event", AsyncMock())
    monkeypatch.setattr(agent, "dispatch_translation", AsyncMock(return_value={"task_id": "initial"}))
    task_state.create_task("initial", status="pending", fields={"project_id": "demo", "kind": "initial_translation"})
    with pending_history_write(ledger, monkeypatch):
        response = await agent.start_agent_job(
            agent.AgentJobStartRequest(plan_id="plan", approved=True), BackgroundTasks(),
        )
        assert response.job_id == "initial"
        assert ledger.get_task("initial")["idempotency_key"] == "plan"


@pytest.mark.asyncio
async def test_concurrent_admission_keeps_one_project_owner(ledger):
    queued = BackgroundTasks()
    results = await asyncio.gather(*(
        projects.run_incremental_update("same", IncrementalUpdateRequest(), queued)
        for _ in range(3)
    ), return_exceptions=True)
    assert len(queued.tasks) == 1
    owner = ledger.get_project_lock("same")["task_id"]
    assert sum(isinstance(r, dict) and r["task_id"] == owner for r in results) == 1
    conflicts = [r for r in results if isinstance(r, HTTPException)]
    assert len(conflicts) == 2
    assert all(r.status_code == 409 and r.detail["existing_task_id"] == owner for r in conflicts)


@pytest.mark.asyncio
async def test_agent_binding_failure_abandons_worker_and_releases_plan(ledger, monkeypatch):
    from unittest.mock import Mock
    from scripts.routers import agent

    registry = Mock()
    registry.consume_plan.return_value = {
        "kind": "translation", "project_id": "demo", "dry_run": False, "execution_args": {},
    }
    monkeypatch.setattr(agent, "agent_registry", registry)
    monkeypatch.setattr(agent, "dispatch_translation", AsyncMock(return_value={"task_id": "queued"}))
    task_state.create_task("queued", status="pending", fields={"project_id": "demo", "kind": "initial_translation"})
    projects.claim_project_translation_lock(task_id="queued", project_id="demo")
    save = ledger.save_task

    def fail_binding(task, **kwargs):
        if task["status"] == "pending":
            raise sqlite3.OperationalError("database is locked")
        return save(task, **kwargs)

    monkeypatch.setattr(ledger, "save_task", fail_binding)
    with pytest.raises(HTTPException) as error:
        await agent.start_agent_job(
            agent.AgentJobStartRequest(plan_id="plan", approved=True), BackgroundTasks(),
        )
    assert error.value.status_code == 503
    assert ledger.get_task("queued")["status"] == "failed"
    assert ledger.get_project_lock("demo") is None
    registry.record_job.assert_not_called()
    registry.release_plan.assert_called_once_with("plan")
