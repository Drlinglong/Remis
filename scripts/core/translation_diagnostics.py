"""Local, task-scoped diagnostic copies, independent of translation artifacts."""
import json
import logging
import re
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .diagnostic_privacy import scrub

CATEGORIES = ("events", "usage", "texts", "payloads", "prompts")
_TASK = ContextVar("diagnostic_task", default=None)
_BATCH = ContextVar("diagnostic_batch", default=None)
_LOCK = threading.RLock()
_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_last_cleanup = None
_logger = logging.getLogger(__name__)


def _root():
    from scripts.app_settings import APP_DATA_DIR
    return Path(APP_DATA_DIR) / "translation_diagnostics"


def _now():
    return datetime.now(timezone.utc)


def _linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def task_dir(task_id):
    if not isinstance(task_id, str) or not _ID.fullmatch(task_id):
        raise ValueError("Invalid diagnostic ID")
    root = _root()
    path = root / task_id
    if _linked(root) or _linked(path):
        raise ValueError("Unsafe diagnostic path")
    return path


def _metadata(path):
    file = path / "task.json"
    if _linked(file) or not file.is_file():
        return None
    meta = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(meta, dict) or meta.get("id") != path.name:
        return None
    datetime.fromisoformat(meta["started_at"])
    if not re.fullmatch("[a-z_]{1,48}", meta["status"]):
        return None
    return meta


def _save(path, meta):
    temp = path / "task.tmp"
    if _linked(temp):
        raise ValueError("Unsafe metadata path")
    temp.write_text(json.dumps(meta), encoding="utf-8")
    temp.replace(path / "task.json")


def _tasks():
    root = _root()
    if not root.is_dir() or _linked(root):
        return
    for path in root.iterdir():
        try:
            meta = _metadata(task_dir(path.name))
            if meta:
                yield path, meta
        except (ValueError, OSError, KeyError, TypeError):
            continue


def cleanup(*, force=True):
    global _last_cleanup
    with _LOCK:
        now = _now()
        if not force and _last_cleanup and now - _last_cleanup < timedelta(hours=12):
            return
        try:
            for path, meta in _tasks():
                if meta["status"] == "running" or not meta.get("ended_at"):
                    continue
                try:
                    if datetime.fromisoformat(meta["ended_at"]) > now - timedelta(days=30):
                        continue
                    for name in CATEGORIES:
                        (path / f"{name}.jsonl").unlink(missing_ok=True)
                    (path / "task.json").unlink()
                    path.rmdir()  # Never recursively delete unexpected files.
                except (ValueError, TypeError, OSError):
                    continue
            _last_cleanup = now
        except OSError:
            _logger.warning("Could not scan local translation diagnostics")


def list_tasks():
    cleanup()
    with _LOCK:
        rows = [{key: meta[key] for key in ("id", "started_at", "status")} for _, meta in _tasks()]
    return sorted(rows, key=lambda row: row["started_at"], reverse=True)


def start_task(task_id):
    try:
        cleanup(force=False)
        with _LOCK:
            path = task_dir(task_id)
            path.mkdir(parents=True, exist_ok=True, mode=0o700)
            existing = _metadata(path)
            if not existing or existing["status"] != "running":
                _save(path, {"id": task_id, "started_at": _now().isoformat(), "status": "running"})
        with task_scope(task_id):
            record("events", "task_started")
    except (ValueError, TypeError, KeyError, OSError):
        _logger.warning("Could not start translation diagnostics")


def finish_task(task_id, status):
    try:
        with _LOCK:
            path = task_dir(task_id)
            meta = _metadata(path)
            if meta and meta["status"] == "running" and status != "running" and re.fullmatch("[a-z_]{1,48}", status):
                meta.update(status=status, ended_at=_now().isoformat())
                _save(path, meta)
                with task_scope(task_id):
                    record("events", "task_finished", status=status)
    except (ValueError, TypeError, KeyError, OSError):
        _logger.warning("Could not finalize translation diagnostics")


@contextmanager
def task_scope(task_id):
    token = _TASK.set(task_id)
    batch = _BATCH.set(None)
    try:
        yield
    finally:
        _BATCH.reset(batch)
        _TASK.reset(token)


@contextmanager
def batch_scope(**data):
    token = _BATCH.set({**(_BATCH.get() or {}), **data})
    try:
        yield
    finally:
        _BATCH.reset(token)


def active(category):
    return bool(_TASK.get()) and category in CATEGORIES


def record(category, event, **data):
    if not active(category):
        return
    try:
        row = scrub({"time": _now().isoformat(), "event": event,
                     "batch": _BATCH.get(), "data": data})
        line = json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
        with _LOCK:
            path = task_dir(_TASK.get()) / f"{category}.jsonl"
            if not _linked(path):
                with path.open("a", encoding="utf-8") as stream:
                    stream.write(line)
    except Exception:
        # Diagnostics are best-effort. Never retry a paid call on recording failure.
        _logger.warning("Could not write a translation diagnostic event")
