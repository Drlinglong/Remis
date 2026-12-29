"""Read-only, bounded reuse of compact Paradox review plans. Never used for edits."""
import json
import sqlite3
from collections import OrderedDict, defaultdict
from hashlib import sha256
from pathlib import Path
from threading import Lock

from starlette.concurrency import run_in_threadpool

from scripts.core.game_adapters.registry import resource_adapter
from scripts.core.services.proofreading_service import ProofreadingDataError
from scripts.core.services.project_manifest_scope import reuse_project_files
from scripts.core.services.review_context import attach_confirmation
from scripts.core.services.review_document import (
    load_document, parse_paradox_pair, protect_archive_rows, source_name_for,
)
from scripts.core.services.review_document_archive import read_review_archive
from scripts.core.services.review_edits import document_lock
from scripts.core.services.review_policy import build_plan, digest
from scripts.schemas.common import LanguageCode
from scripts.utils.i18n_utils import iso_to_paradox


class CompactPlans:
    """Keep only serialized summaries, with a fixed memory budget per process."""

    def __init__(self, budget=8 * 1024 * 1024):
        self.budget = budget
        self.size = 0
        self.items = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            raw = self.items.get(key)
            if raw is None:
                return None
            self.items.move_to_end(key)
        return json.loads(raw)

    def put(self, key, view):
        raw = json.dumps(view, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > self.budget:
            return
        with self.lock:
            self.size -= len(self.items.pop(key, b""))
            self.items[key] = raw
            self.size += len(raw)
            while self.size > self.budget or len(self.items) > 2048:
                self.size -= len(self.items.popitem(last=False)[1])


_plans = CompactPlans()


def _source_index(files):
    sources = defaultdict(list)
    for item in files:
        if item.get("file_type") == "source" and item.get("file_path"):
            path = Path(item["file_path"])
            sources[path.name.casefold()].append(path)
    return sources


def _pair(service, project, target, sources):
    # Unsupported formats, ambiguous names and template fallbacks use the full loader.
    if target.suffix.lower() not in {".yml", ".yaml"} or resource_adapter(project.get("game_id")):
        return None
    current = service._detect_paradox_language(str(target), target.name)
    source = iso_to_paradox(project.get("source_language", "en"))
    matches = sources.get(source_name_for(target, source, current).casefold(), [])
    if current == source or len(matches) != 1 or target.is_symlink():
        return None
    path = matches[0].resolve()
    if not path.is_file() or target.samefile(path):
        return None
    try:
        language = LanguageCode.from_str(current).value
    except ValueError:
        return None
    return path, language


def _compact(project_id, file_id, doc, stored, confirmation):
    plan = build_plan(project_id, file_id, doc, stored)
    attach_confirmation(project_id, file_id, doc, plan, confirmation)
    plan.pop("entries")
    return plan


def _overview_pair(service, project, project_id, file_id, target, sources, ledger):
    pair = _pair(service, project, target, sources)
    if not pair:
        return None
    source, language = pair
    original, translation = source.read_bytes(), target.read_bytes()
    revision = sha256(translation).hexdigest()
    stored = ledger.read(project_id, file_id)
    confirmation = ledger.context_review(project_id, file_id) if stored["findings"] else None
    archive = read_review_archive(service.archive_manager, project_id, source, language)
    # Hash actual evidence, including decisions and archive protection. An external
    # editor may restore timestamps, and another process may commit in WAL mode.
    root = project.get("source_path")
    key = digest([
        str(ledger.path), project_id, file_id, str(Path(root).resolve()) if root else None,
        str(target.resolve()), str(source), language, sha256(original).hexdigest(),
        revision, stored, confirmation, archive,
    ])
    view = _plans.get(key)
    if view is None:
        doc, _ = parse_paradox_pair(
            project, target, revision, translation.decode("utf-8-sig"),
            original.decode("utf-8-sig"), language,
        )
        if not doc["write_blocked"]:
            protect_archive_rows(doc["rows"], archive)
        view = _compact(project_id, file_id, doc, stored, confirmation)
        if sha256(target.read_bytes()).hexdigest() != revision or source.read_bytes() != original:
            raise ValueError("stale_document")
        _plans.put(key, view)
    return view


async def _view(service, project, project_id, file_id, target, sources, ledger):
    async with document_lock(project_id, file_id):
        view = await run_in_threadpool(
            _overview_pair, service, project, project_id, file_id, target, sources, ledger,
        )
        if view is not None:
            return view
        doc = await load_document(service, project_id, file_id)
        stored = await run_in_threadpool(ledger.read, project_id, file_id)
        confirmation = await run_in_threadpool(ledger.context_review, project_id, file_id) if stored["findings"] else None
        return await run_in_threadpool(_compact, project_id, file_id, doc, stored, confirmation)


@reuse_project_files
async def overview(service, project_id, ids, ledger, disconnected):
    project = await service.project_manager.get_project(project_id)
    if not project:
        raise ProofreadingDataError("project_not_found", "Review project no longer exists.")
    files = await service.project_manager.get_project_files(project_id)
    targets = {item["file_id"]: item["file_path"] for item in files if item.get("file_type") == "translation" and item.get("file_path")}
    sources = _source_index(files)
    results = []
    for file_id in ids:
        if await disconnected():
            break
        item = {"file_id": file_id, "view": None, "error": None}
        if file_id not in targets:
            item["error"] = "file_not_indexed"
        else:
            try:
                item["view"] = await _view(
                    service, project, project_id, file_id, Path(targets[file_id]), sources, ledger,
                )
            except (OSError, ValueError, sqlite3.Error):
                item["error"] = "load_failed"
        results.append(item)
    return {"files": results}
