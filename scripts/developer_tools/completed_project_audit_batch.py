"""Read already-applied Agent Batch files and their retained source and acceptance evidence."""

import hashlib
import json
from pathlib import Path
from urllib.parse import quote

from scripts.core.batch_artifacts import fingerprint
from scripts.core.batch_rendering import render_outputs
from scripts.core.batch_repository import BatchConflict
from scripts.core.batch_sources import language_configuration
from scripts.core.game_adapters.registry import get_adapter
from scripts.core.game_adapters.workflow_bridge import safe_output
from scripts.core.services.agent_game_output_service import _is_reparse, _walk_without_links


MANIFEST = ".remis-batch-output.json"


def read_native_snapshot(project_id, job_id, version, port):
    from scripts.developer_tools.completed_project_audit_source import agent_getter

    get = agent_getter(port)
    route = f"/api/agent/batch-jobs/{quote(job_id, safe='')}"
    job = get(route)
    require_applied(job, project_id, job_id, version)
    source = get(f"{route}/artifacts/source")
    collection = get(f"{route}/artifacts/collection")
    try:
        return applied_snapshot(job, source, collection)
    except (KeyError, TypeError, BatchConflict) as exc:
        raise ValueError("Batch evidence is incomplete or cannot be joined to the applied output") from exc


def require_applied(job, project_id, job_id, version):
    if (
        job.get("project_id") != project_id or job.get("id") != job_id or job.get("apply_status") != "applied"
        or job.get("apply_plan_id") != version or len(job.get("output_paths") or []) != 1
    ):
        raise ValueError("Specify the requested project's applied Batch job and exact apply_plan_id as version")


def applied_snapshot(job, source, collection):
    from scripts.app_settings import GAME_PROFILES_BY_ID

    root = Path(job["output_paths"][0])
    manifest_path = root.parent / MANIFEST
    if (
        not root.is_absolute() or root.drive.startswith("\\\\") or not root.is_dir()
        or any(_is_reparse(path) for path in (manifest_path, root, *root.parents))
    ):
        raise ValueError("Batch output is missing or linked")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = {"id": job["apply_plan_id"], "project_id": job["project_id"], "job_id": job["id"],
                "source_artifact": fingerprint(source), "collection_artifact": fingerprint(collection)}
    if (
        any(manifest.get(key) != value for key, value in expected.items())
        or manifest["collection_artifact"] != job["collection_artifact"]
        or source["project_id"] != job["project_id"]
        or root.name != manifest["target_locale"]
        or root.parent.name != manifest["id"]
    ):
        raise ValueError("Applied Batch provenance does not match the job and retained evidence")

    output_hashes = manifest["file_hashes"]
    disk_paths = {path.relative_to(root).as_posix() for path in _walk_without_links(root)}
    if disk_paths != output_hashes.keys():
        raise ValueError("Applied Batch file set changed")
    language = language_configuration(manifest["target_locale"], manifest.get("game_language_slot"))
    adapter = get_adapter(GAME_PROFILES_BY_ID[source["game_id"]])
    accepted = collection["translations"]
    complete = set(collection["complete_file_ids"])
    entries = []
    matched = set()
    applied_files = 0
    for file in source["files"]:
        if file["file_id"] not in complete:
            continue
        outputs = render_outputs({**source, "files": [file]}, [file["file_id"]], accepted, language)
        if not outputs.keys() & disk_paths:
            continue  # The operator applied a subset of complete resources.
        if outputs.keys() - disk_paths or outputs.keys() & matched:
            raise ValueError("An applied output has no unique complete source resource")
        matched.update(outputs)
        entries.extend(applied_entries(root, outputs, file, output_hashes, language["code"], adapter, accepted))
        applied_files += 1
    if matched != disk_paths:
        raise ValueError("An applied output has no complete source resource")
    return {
        "project_id": job["project_id"],
        "job_id": job["id"],
        "version": job["apply_plan_id"],
        "entries": entries,
        "scope": {"basis": "applied_agent_batch", "game_id": source["game_id"],
                  "output_paths": [str(root)], "output_file_count": len(matched),
                  "unapplied_source_file_count": len(source["files"]) - applied_files,
                  "collection_diagnostic_count": len(collection["diagnostics"]),
                  "system_status": "Persisted Batch acceptance for files included in apply"},
    }


def applied_entries(root, outputs, file, hashes, locale, adapter, accepted):
    source = {entry["key"]: entry for entry in file["entries"]}
    covered = set()
    for relative, rendered in outputs.items():
        path = safe_output(root, relative)
        raw = path.read_bytes()
        if raw != rendered.encode("utf-8") or hashlib.sha256(raw).hexdigest() != hashes[relative]:
            raise ValueError("An applied Batch translation changed")
        if adapter.id == "surviving_mars_csv":
            from scripts.core.surviving_mars_csv import parse_text
            document = parse_text(raw.decode("utf-8"))
            candidates = ((entry.key, document.rows[entry.row_index][2], entry.line_number)
                          for entry in document.entries)
        else:
            document = adapter.parse_text(raw.decode("utf-8"), path)
            candidates = ((entry.key, entry.value, entry.line_number) for entry in document.entries)
        for key, value, line in candidates:
            if key not in source:
                continue
            if value != accepted[source[key]["id"]] or key in covered:
                raise ValueError("An applied Batch entry has inconsistent final text")
            covered.add(key)
            yield {"target_language": locale, "file": relative, "key": key, "line_number": line,
                   "source_file_id": file["file_id"], "source": source[key]["source"], "translation": value,
                   "context": source[key].get("context", ""), "system_marks": [], "stratum": "released"}
    if covered != source.keys():
        raise ValueError("An accepted Batch entry is missing from the applied files")
