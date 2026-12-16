"""Cooperative cancellation boundary for background translation workflows."""

from functools import wraps
import sqlite3

from scripts.core.parallel_processor import ProcessingCancelledError
from scripts.core.translation_diagnostics import finish_task, record, start_task, task_scope
from scripts.shared import task_state


def _finalize_cancelled(task_id: str) -> None:
    task_state.update_task(
        task_id,
        status="cancelled",
        message="Translation cancelled. No further provider requests will be made.",
        append_log="Translation cancelled. No further provider requests will be made.",
        progress={"stage": "Cancelled"},
        push=True,
    )


def cancellable_translation_workflow(workflow):
    """Own the cancellation and diagnostic context of a background translation."""
    @wraps(workflow)
    def wrapped(*args, **kwargs):
        task_id = str(args[0] if args else kwargs["task_id"])
        start_task(task_id)
        with task_scope(task_id):
            try:
                return _run_cancellable(workflow, task_id, args, kwargs)
            finally:
                _finish_from_task_state(task_id)

    return wrapped


def _finish_from_task_state(task_id):
    try:
        task = task_state.get_task(task_id) or {}
    except (OSError, sqlite3.Error):
        return
    status = task.get("status")
    if status in task_state.TERMINAL_TASK_STATUSES:
        finish_task(task_id, status)


def _run_cancellable(workflow, task_id, args, kwargs):
    if task_state.is_task_cancellation_requested(task_id):
        _finalize_cancelled(task_id)
        return None
    try:
        result = workflow(*args, **kwargs)
    except ProcessingCancelledError:
        _finalize_cancelled(task_id)
        return None
    except BaseException as error:
        record("events", "workflow_error", error_type=type(error).__name__)
        # A stop request must leave the sticky cancelling state even if the workflow raises.
        if task_state.is_task_cancellation_requested(task_id):
            _finalize_cancelled(task_id)
        raise
    if task_state.is_task_cancellation_requested(task_id):
        _finalize_cancelled(task_id)
    return result
