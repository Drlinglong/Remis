"""Run synchronous ledger admission without starving async SQLite writers."""

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from scripts.core.services.initial_translation_start_service import ProjectTranslationLockError
from scripts.shared import task_state


async def run_translation_admission(operation, *args, **kwargs):
    try:
        return await run_in_threadpool(operation, *args, **kwargs)
    except task_state.TaskPersistenceError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "task_persistence_failed", "message": "The translation task could not be recorded. Retry safely."},
        ) from exc
    except (task_state.DuplicateTaskError, ProjectTranslationLockError) as exc:
        existing_id = (
            exc.existing_task.get("task_id")
            if isinstance(exc, task_state.DuplicateTaskError)
            else exc.existing_task_id
        )
        raise HTTPException(
            status_code=409,
            detail={
                "code": "duplicate_task",
                "message": "This project already has a translation task in progress.",
                "existing_task_id": existing_id,
            },
        ) from exc
