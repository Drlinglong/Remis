"""Reconcile explicitly reviewed file edits with an existing job's baseline."""

import hashlib
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from scripts.core.archive_manager import archive_manager
from scripts.core.loc_parser import parse_loc_file
from scripts.core.services.legacy_shell_baseline_evidence import read_legacy_shell_evidence
from scripts.shared import task_state
from scripts.shared.services import project_manager
from scripts.schemas.agent_language import AgentCustomLangConfig

router = APIRouter(prefix="/api/agent", tags=["agent-baseline"])


class BaselineSyncRequest(BaseModel):
    approved: bool = False
    file_name: str
    keys: list[str] = Field(min_length=1, max_length=100)
    expected_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class BaselineAssociationRequest(BaseModel):
    approved: bool = False


class LegacyShellBaselineRequest(BaseModel):
    legacy_version_id: int = Field(gt=0)
    custom_lang_config: AgentCustomLangConfig
    translation_file_ids: list[str] = Field(min_length=1, max_length=2000)


class LegacyShellBaselineAdoptRequest(LegacyShellBaselineRequest):
    approved: bool = False
    expected_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.post("/projects/{project_id}/baseline/shell/preview")
async def preview_legacy_shell_baseline(project_id: str, request: LegacyShellBaselineRequest):
    return await _legacy_shell_baseline(project_id, request)


@router.post("/projects/{project_id}/baseline/shell/adopt")
async def adopt_legacy_shell_baseline(project_id: str, request: LegacyShellBaselineAdoptRequest):
    if not request.approved:
        raise _error(409, "approval_required", "Approval is required to adopt the verified shell baseline.")
    return await _legacy_shell_baseline(project_id, request, request.expected_fingerprint)


async def _legacy_shell_baseline(project_id, request, expected_fingerprint=None):
    from scripts.core.services.legacy_shell_baseline_archive_service import (
        apply_legacy_shell_baseline,
        plan_legacy_shell_baseline,
    )

    project = await project_manager.get_project(project_id)
    if not project:
        raise _error(404, "project_not_found", "Project not found.")
    shell = request.custom_lang_config.model_dump()
    registered_files = await project_manager.get_project_files(project_id)
    try:
        originals, translations, provenance = read_legacy_shell_evidence(
            project, registered_files, request.legacy_version_id, shell, request.translation_file_ids,
        )
        args = (archive_manager, project_id, request.legacy_version_id, shell, originals, translations)
        result = (plan_legacy_shell_baseline(*args) if expected_fingerprint is None
                  else apply_legacy_shell_baseline(*args, expected_fingerprint=expected_fingerprint))
    except ValueError as exc:
        raise _error(409, "shell_baseline_evidence_conflict", str(exc)) from exc
    except OSError as exc:
        raise _error(409, "shell_baseline_evidence_unavailable", "A registered baseline file is missing or unreadable.") from exc
    if expected_fingerprint is not None and result["status"] == "applied":
        from scripts.routers.agent import agent_registry
        agent_registry.record_event(
            "legacy_shell_baseline_adopted",
            project_id=project_id,
            legacy_version_id=request.legacy_version_id,
            version_id=result["version_id"],
            fingerprint=result["fingerprint"],
            run_id=provenance["run_id"],
        )
    return {
        **result, **provenance, "custom_lang_config": shell, "paid_calls": False,
        "writes_archive": expected_fingerprint is not None and result["status"] == "applied",
        "allowed_actions": ["adopt_shell_baseline"] if expected_fingerprint is None else ["preview_incremental_translation"],
    }


@router.post("/projects/{project_id}/baseline/associate")
async def associate_project_baseline(project_id: str, request: BaselineAssociationRequest):
    """Use the product's archive check to attach a legacy local-source identity."""
    if not request.approved:
        raise _error(409, "approval_required", "Approval is required to associate an existing baseline.")
    project = await project_manager.get_project(project_id)
    if not project:
        raise _error(404, "project_not_found", "Project not found.")
    from scripts.core.services.agent_baseline_association_service import associate_baseline
    try:
        result = await associate_baseline(project_id, project, project_manager)
    except ValueError as exc:
        code = str(exc) if str(exc) in {"baseline_not_found", "baseline_identity_conflict"} else "baseline_unavailable"
        raise _error(409, code, "An exact, non-conflicting existing baseline is required.") from exc
    from scripts.routers.agent import agent_registry
    agent_registry.record_event("baseline_associated", project_id=project_id, exists=result["exists"])
    return result


def _error(status, code, message):
    return HTTPException(status, detail={"code": code, "message": message, "retryable": False})


def reviewed_entries(root: Path, request: BaselineSyncRequest):
    root = root.resolve()
    candidate = (root / request.file_name).resolve()
    if not candidate.is_relative_to(root) or candidate.suffix.lower() != ".yml":
        raise _error(403, "invalid_output_file", "Select a localization file inside this job's output.")
    if not candidate.is_file():
        raise _error(404, "output_file_missing", "The selected output file is missing.")
    if hashlib.sha256(candidate.read_bytes()).hexdigest() != request.expected_sha256:
        raise _error(409, "output_revision_conflict", "The reviewed file has changed.")
    values = dict(parse_loc_file(candidate))
    keys = list(dict.fromkeys(request.keys))
    if any(key not in values for key in keys):
        raise _error(400, "entry_not_found", "Every key must identify an eligible entry in the reviewed file.")
    return candidate, [{"key": key, "translation": values[key]} for key in keys]


@router.post("/jobs/{job_id}/baseline/sync")
async def sync_reviewed_baseline(job_id: str, request: BaselineSyncRequest):
    if not request.approved:
        raise _error(409, "approval_required", "Explicit approval is required to synchronize reviewed edits.")
    # Reuse the same registered-output boundary as export; never accept a root from callers.
    from scripts.routers.agent import agent_registry, _export_candidate

    job = agent_registry.get_job(job_id)
    if not job:
        raise _error(404, "job_not_found", "Agent job not found.")
    task = task_state.get_task(job_id) or {}
    if task.get("status", (job.get("last_snapshot") or {}).get("status")) != "completed":
        raise _error(409, "job_not_completed", "Wait for this job to finish before synchronizing edits.")
    args = job.get("execution_args") or {}
    languages = args.get("target_lang_codes") or []
    if len(languages) != 1:
        raise _error(409, "ambiguous_language", "Baseline synchronization requires a single target language.")
    _, root = _export_candidate(task, job, None)
    candidate, entries = reviewed_entries(root, request)
    project = await project_manager.get_project(job["project_id"])
    if not project:
        raise _error(404, "project_not_found", "Project not found.")
    try:
        count = archive_manager.update_translations(
            project["name"], str(candidate), entries, str(languages[0]),
            project_id=job["project_id"],
        )
    except Exception as exc:
        raise _error(409, "baseline_sync_failed", "Existing baseline could not be synchronized; no keys were skipped.") from exc
    agent_registry.record_event("baseline_synchronized", project_id=job["project_id"], job_id=job_id, entry_count=count)
    return {"status": "synchronized", "updated_entries": count, "language": languages[0],
            "file_sha256": request.expected_sha256, "validation_refreshed": False}
