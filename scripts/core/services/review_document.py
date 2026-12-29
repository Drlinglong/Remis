"""Project review evidence and targeted saves over the proofreading service."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
import sqlite3
from typing import Any

from scripts.core import surviving_mars_csv
from scripts.core.game_adapters.registry import resource_adapter
from scripts.core.paradox_localization_parser import ParseReport, parse_text, patch_text
from scripts.core.services.project_manifest_scope import reuse_project_files
from scripts.core.services.proofreading_service import ProofreadingConflictError, ProofreadingDataError
from scripts.core.services.review_document_archive import matches_review_baseline, read_review_archive
from scripts.core.services.surviving_mars_proofreading import _source_file, _target_language
from scripts.schemas.common import LanguageCode
from scripts.utils.i18n_utils import iso_to_paradox


@dataclass(frozen=True)
class ReviewPatch:
    target_path: Path
    base_revision: str
    source_path: Path
    source_revision: str
    text: str
    entries: list[dict]


@dataclass(frozen=True)
class ParadoxDocument:
    target_path: Path
    source_path: Path
    source_revision: str
    target: ParseReport


def _read(path: Path) -> tuple[str, str]:
    data = path.read_bytes()
    return sha256(data).hexdigest(), data.decode("utf-8-sig")


def _document(revision: str, language: str | None, rows: list[dict], reason=None, unpaired=0) -> dict:
    return {
        "revision": revision, "language": language, "rows": rows,
        "write_blocked": reason, "unpaired_count": unpaired,
    }


def _paired_rows(source_entries, target_entries) -> tuple[list[dict], int]:
    sources = defaultdict(list)
    targets = Counter(entry.key for entry in target_entries)
    # Receipts distinguish occurrences, but game lookups ignore version suffixes.
    # The archive cannot address an occurrence. Keep every colliding row read-only.
    base_counts = Counter(entry.base_key for entry in target_entries)
    for entry in source_entries:
        sources[entry.key].append(entry)

    rows = []
    seen = Counter()
    for target in target_entries:
        key = target.key
        seen[key] += 1
        if len(sources[key]) != targets[key]:
            continue
        occurrence = seen[key]
        source = sources[key][occurrence - 1]
        rows.append({
            "key": key,
            "occurrence": occurrence,
            "source": source.value,
            "target": target.value,
            "line_number": target.line_number,
            "protected": base_counts[target.base_key] > 1 or getattr(source, "status", "eligible") != "eligible",
        })
    unpaired = sum(
        max(len(sources[key]), targets[key])
        for key in sources.keys() | targets.keys()
        if len(sources[key]) != targets[key]
    )
    return rows, unpaired


def source_name_for(target, source_lang, target_lang):
    return re.sub(
        re.escape(f"_l_{target_lang}"), f"_l_{source_lang}", target.name, flags=re.IGNORECASE,
    )


async def _indexed_sources(service, project_id, target, source_lang, target_lang) -> set[Path]:
    source_name = source_name_for(target, source_lang, target_lang)
    indexed = await service.project_manager.get_project_files(project_id)
    return {
        Path(item["file_path"]).resolve()
        for item in indexed
        if item.get("file_type") == "source" and item.get("file_path")
        and Path(item["file_path"]).name.casefold() == source_name.casefold()
    }


def _protect_archive_divergence(service, rows, project_id, source_path, language) -> None:
    try:
        archived = read_review_archive(service.archive_manager, project_id, source_path, language)
    except (OSError, sqlite3.Error):
        return
    protect_archive_rows(rows, archived)


def protect_archive_rows(rows, archived):
    records = defaultdict(list)
    for record in archived:
        records[record["key"]].append(record)
    for row in rows:
        matches = records.get(row["key"], [])
        if not matches:
            continue
        record = matches[0]
        previous = record.get("translation")
        if (
            len(matches) > 1 or record.get("locked") or record.get("manual_locked")
            or (previous is not None and not matches_review_baseline(previous, row["target"]))
        ):
            row["protected"] = True


async def _paradox(service, project_id, project, path) -> tuple[dict, ParadoxDocument | None]:
    revision, target_text = _read(path)
    current_lang = service._detect_paradox_language(str(path), path.name)
    source_lang = iso_to_paradox(project.get("source_language", "en"))
    try:
        language = LanguageCode.from_str(current_lang).value
    except ValueError:
        return _document(revision, None, [], "unsupported_language"), None

    source = None
    if current_lang != source_lang:
        sources = await _indexed_sources(service, project_id, path, source_lang, current_lang)
        if len(sources) > 1:
            return _document(revision, language, [], "ambiguous_source"), None
        if sources:
            source = sources.pop()
        else:
            source = await service.find_source_template(str(path), source_lang, current_lang, project_id)
            root = project.get("source_path")
            if source and root and not Path(source).resolve().is_relative_to(Path(root).resolve()):
                source = None
    if not source or not Path(source).is_file() or path.samefile(source):
        return _document(revision, language, [], "source_fallback"), None

    source_path = Path(source)
    source_revision, source_text = _read(source_path)
    doc, target_report = parse_paradox_pair(project, path, revision, target_text, source_text, language)
    if doc["write_blocked"] is None:
        _protect_archive_divergence(service, doc["rows"], project_id, source_path, language)
    if sha256(path.read_bytes()).hexdigest() != revision:
        raise ValueError("stale_document")
    return doc, ParadoxDocument(path, source_path, source_revision, target_report)


def parse_paradox_pair(project, path, revision, target_text, source_text, language):
    target_report = parse_text(target_text)
    source_report = parse_text(source_text)
    rows, unpaired = _paired_rows(source_report.entries, target_report.entries)
    reason = _paradox_write_block(project, path, source_report, target_report)
    return _document(revision, language, rows, reason, unpaired), target_report


def _paradox_write_block(project, target_path, source_report, target_report) -> str | None:
    source_root = project.get("source_path")
    if source_root and target_path.resolve().is_relative_to(Path(source_root).resolve()):
        return "source_resource"
    if target_path.is_symlink():
        return "linked_target"
    if source_report.diagnostics or target_report.diagnostics:
        return "parse_diagnostics"
    source_keys = Counter(entry.key for entry in source_report.entries)
    target_keys = Counter(entry.key for entry in target_report.entries)
    if source_keys != target_keys:
        return "missing_keys"
    return None


async def _structured_preview(service, project_id, file_id, path) -> dict:
    try:
        data = await service.get_proofread_data(project_id, file_id)
    except ValueError as exc:
        raise ValueError("source_unavailable") from exc
    raw_rows = [
        row for row in data["rows"]
        if row["row_type"] == "translation" and row.get("editable")
    ]
    # The structured source binding uses a map keyed by key, so it cannot
    # establish occurrence-specific source evidence for duplicate keys.
    counts = Counter(row["key"] for row in raw_rows)
    rows = [
        {
            "key": row["key"], "occurrence": 1, "source": row["source_value"],
            "target": row["final_value"], "line_number": row.get("line_number"),
            "protected": True,
        }
        for row in raw_rows if counts[row["key"]] == 1
    ]
    revision, _ = _read(path)
    if revision != data["document_revision"]:
        raise ValueError("stale_document")
    unpaired = sum(row["row_type"] == "translation" for row in data["rows"]) - len(rows)
    return _document(revision, data.get("target_language"), rows, "unsupported_write_format", unpaired)


def _mars_preview(project, path) -> dict:
    revision, _ = _read(path)
    language = _target_language(path)
    source_path = _source_file(project, path)
    if not source_path or source_path.samefile(path):
        return _document(revision, language, [], "source_fallback")
    rows, unpaired = _paired_rows(
        surviving_mars_csv.entries(source_path),
        surviving_mars_csv.entries(path, "Translation"),
    )
    for row in rows:
        row["protected"] = True
    if _read(path)[0] != revision:
        raise ValueError("stale_document")
    return _document(revision, language, rows, "unsupported_write_format", unpaired)


@reuse_project_files
async def _load(service, project_id, file_id) -> tuple[dict, ParadoxDocument | None]:
    try:
        project, file_path = await service._resolve_target_file_path(project_id, file_id, translation_only=True)
        path = Path(file_path)
        if resource_adapter(project.get("game_id")):
            return await _structured_preview(service, project_id, file_id, path), None
        if surviving_mars_csv.is_table_file(path):
            return _mars_preview(project, path), None
        if path.suffix.casefold() in {".yml", ".yaml"}:
            return await _paradox(service, project_id, project, path)
        return _document(sha256(path.read_bytes()).hexdigest(), None, [], "unsupported_format"), None
    except ProofreadingDataError as exc:
        raise ValueError(exc.code) from exc
    except (OSError, UnicodeError) as exc:
        raise ValueError("document_unavailable") from exc


async def load_document(proofreading_service, project_id: str, file_id: str) -> dict:
    """Load source and on-disk target evidence without substituting archive values."""
    document, _ = await _load(proofreading_service, project_id, file_id)
    return document


def _validated_changes(document: dict, changes: list[dict]) -> dict[str, str]:
    rows = {(row["key"], row["occurrence"]): row for row in document["rows"]}
    edits = {}
    for change in changes:
        key = change.get("key")
        occurrence = change.get("occurrence")
        if not isinstance(key, str) or type(occurrence) is not int or occurrence < 1:
            raise ValueError("invalid_position")
        row = rows.get((key, occurrence))
        if row is None:
            raise ValueError("unknown_entry")
        if row["protected"]:
            raise ValueError("protected_entry")
        if key in edits:
            raise ValueError("duplicate_changes")
        if change.get("source") != row["source"] or change.get("target") != row["target"]:
            raise ValueError("stale_entry")
        replacement = change.get("replacement")
        if not isinstance(replacement, str) or "\0" in replacement:
            raise ValueError("invalid_replacement")
        edits[key] = replacement
    return {key: replacement for key, replacement in edits.items() if replacement != rows[key, 1]["target"]}


def _render(report: ParseReport, edits: dict[str, str]) -> str:
    # Also guard the final key-based patch against accidental fan-out.
    counts = Counter(entry.base_key for entry in report.entries)
    if any(counts[entry.base_key] != 1 for entry in report.entries if entry.key in edits):
        raise ValueError("protected_entry")
    rendered = patch_text(report.source_text, ((entry, edits[entry.key]) for entry in report.entries if entry.key in edits))
    verification = parse_text(rendered)
    expected = [(entry.key, edits.get(entry.key, entry.value)) for entry in report.entries]
    if verification.diagnostics or [(entry.key, entry.value) for entry in verification.entries] != expected:
        raise ValueError("lossy_rewrite")
    return rendered


async def save_document(
    proofreading_service, project_id: str, file_id: str, document: dict, changes: list[dict[str, Any]]
) -> bool:
    """Apply approved changes against the current evidence, then verify persistence."""
    if document.get("has_draft"):
        raise ValueError("unresolved_draft")
    current, paradox = await _load(proofreading_service, project_id, file_id)
    if any(current[field] != document.get(field) for field in ("revision", "language", "rows")):
        raise ValueError("stale_document")
    if current["write_blocked"] or paradox is None:
        raise ValueError(current["write_blocked"] or "unsupported_write_format")
    edits = _validated_changes(current, changes)
    if not edits:
        return False
    patch = ReviewPatch(
        target_path=paradox.target_path,
        base_revision=current["revision"],
        source_path=paradox.source_path,
        source_revision=paradox.source_revision,
        text=_render(paradox.target, edits),
        entries=[
            {
                "key": row["key"], "translation": edits[row["key"]],
                "source": row["source"], "previous": row["target"],
            }
            for row in current["rows"] if row["key"] in edits
        ],
    )
    try:
        return await proofreading_service.save_review_patch(project_id, file_id, patch)
    except ProofreadingConflictError as exc:
        raise ValueError("stale_document") from exc
    except ProofreadingDataError as exc:
        raise ValueError(exc.code) from exc
