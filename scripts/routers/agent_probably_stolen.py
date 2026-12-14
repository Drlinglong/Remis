"""Approval-gated native overlay exports; deployment remains manual."""
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from scripts.core.services.probably_stolen_export import inspect_overlay, export_overlay
from scripts.core.services.agent_game_output_service import preview_game_output, _path_has_reparse

router = APIRouter(prefix="/api/agent/probably-stolen", tags=["Agent API"])


class ExportPlanRequest(BaseModel):
    job_id: str
    output_folder_name: str | None = None
    target_language: str | None = None
    target_languages: list[str] | None = None
    translation_file_ids: list[str] | None = Field(default=None, min_length=1, max_length=8)
    source_binding_project_id: str | None = None


class ExportRequest(BaseModel):
    plan_id: str
    approved: bool = False


def failure(code, message):
    return HTTPException(409, detail={"code": code, "message": message})


@router.post("/export/plan")
async def plan_export(request: ExportPlanRequest):
    from scripts.routers import agent
    metadata = agent.agent_registry.get_job(request.job_id)
    if not metadata:
        raise HTTPException(404, detail={"code": "job_not_found"})
    project = await agent.project_manager.get_project(metadata["project_id"])
    if (project or {}).get("game_id") != "probably_stolen":
        raise failure("wrong_game", "Select a Probably Stolen job")
    task = agent.task_state.get_task(request.job_id) or metadata.get("last_snapshot") or {}
    if task.get("status") != "completed":
        raise failure("job_not_complete", "Export requires a completed translation job")
    if request.translation_file_ids is not None:
        return await _project_multilingual_plan(request, metadata, agent)
    if request.source_binding_project_id is not None:
        raise failure("binding_refresh_selection_required", "Binding refresh requires explicit project translation file IDs")
    _, job_root = agent._export_candidate(task, metadata, request.output_folder_name)
    packages = preview_game_output(project, [job_root], destination_root=Path(agent.DEST_DIR))["packages"]
    if request.target_languages:
        return _multilingual_plan(request, metadata, job_root, packages, agent)
    selected = [item for item in packages if request.target_language is None or item["language"] == request.target_language]
    if len(selected) != 1:
        raise failure("language_selection_required", "Select one target_language from the job export preview")
    root = Path(selected[0]["package_root"])
    try:
        preview = inspect_overlay(root)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise failure("overlay_invalid", str(exc)) from exc
    plan = agent.agent_registry.create_plan(
        project_id=metadata["project_id"], kind="probably_stolen_export", dry_run=False,
        execution_args={"source_path": str(root), "job_output_root": str(job_root),
                        "fingerprint": preview["fingerprint"], "job_id": request.job_id},
        summary="Export an independent translation Mod ZIP; enable alongside the original Mod.",
        inspection=preview,
    )
    return {"plan_id": plan["plan_id"], "expires_at": plan["expires_at"], **preview,
            "requires_approval": True, "allowed_actions": ["approve_overlay_export"]}


@router.post("/export")
async def create_export(request: ExportRequest):
    from scripts.routers import agent
    try:
        plan = agent.agent_registry.consume_plan(request.plan_id, approved=request.approved)
    except (KeyError, TimeoutError, RuntimeError, PermissionError) as exc:
        raise failure("export_plan_rejected", str(exc)) from exc
    try:
        if plan.get("kind") != "probably_stolen_export":
            raise ValueError("Wrong plan type")
        args = plan["execution_args"]
        if args.get("source_paths"):
            return await _multilingual_export(plan, args, agent)
        root = Path(args["source_path"])
        job_root = Path(args["job_output_root"])
        destination = Path(agent.DEST_DIR).resolve()
        if (job_root.parent.resolve() != destination or not root.is_relative_to(job_root)
                or _path_has_reparse(destination, root.relative_to(destination))):
            raise ValueError("Output is outside managed job storage")
        result = export_overlay(root, Path(agent.DEST_DIR) / "probably-stolen-exports", args["fingerprint"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        agent.agent_registry.release_plan(request.plan_id)
        raise failure("overlay_export_rejected", str(exc)) from exc
    agent.agent_registry.record_event("probably_stolen_export", project_id=plan["project_id"],
                                      job_id=args["job_id"], **result)
    return result


def _multilingual_plan(request, metadata, job_root, packages, agent):
    from scripts.core.services.probably_stolen_multilingual import inspect_multilingual
    targets = request.target_languages
    selected = [p for p in packages if p["language"] in targets]
    if len(targets) != len(set(targets)) or len(selected) != len(targets):
        raise failure("language_selection_invalid", "Each requested language must have one validated output")
    paths = [p["package_root"] for p in selected]
    preview = inspect_multilingual([Path(p) for p in paths])
    plan = agent.agent_registry.create_plan(project_id=metadata["project_id"], kind="probably_stolen_export", dry_run=False,
        execution_args={"source_paths": paths, "job_output_root": str(job_root), "fingerprint": preview["fingerprint"], "job_id": request.job_id},
        summary="Export one multilingual independent translation Mod", inspection=preview)
    return {"plan_id": plan["plan_id"], "expires_at": plan["expires_at"], **preview,
            "requires_approval": True, "allowed_actions": ["approve_overlay_export"]}


async def _multilingual_export(plan, args, agent):
    from scripts.core.services.probably_stolen_multilingual import export_multilingual
    roots = [Path(p) for p in args["source_paths"]]
    destination = Path(agent.DEST_DIR).resolve()
    if args.get("project_file_ids"):
        current = await _project_roots(plan["project_id"], args["project_file_ids"], None, agent)
        if current != roots:
            raise ValueError("Project output registration changed after preview")
    else:
        job_root = Path(args["job_output_root"])
        if job_root.parent.resolve() != destination or any(not root.is_relative_to(job_root)
                or _path_has_reparse(destination, root.relative_to(destination)) for root in roots):
            raise ValueError("Output is outside managed job storage")
    binding = await _binding_refresh(args.get("source_binding_project_id"), agent)
    result = export_multilingual(roots, destination / "probably-stolen-exports", args["fingerprint"], binding)
    agent.agent_registry.record_event("probably_stolen_export", project_id=plan["project_id"], job_id=args["job_id"], **result)
    return result


async def _project_roots(project_id, file_ids, targets, agent):
    from scripts.core.services.probably_stolen_export_selection import project_output_roots
    repository = agent.task_state.get_repository()
    if repository and repository.get_project_lock(project_id):
        raise ValueError("Project has an active writer")
    return await project_output_roots(project_id, file_ids, targets, agent.project_manager, agent.DEST_DIR)


async def _project_multilingual_plan(request, metadata, agent):
    from scripts.core.services.probably_stolen_multilingual import inspect_multilingual
    if request.output_folder_name is not None or request.target_language is not None:
        raise failure("ambiguous_output_selection", "Use project file IDs without a job folder or single-language selector")
    try:
        roots = await _project_roots(metadata["project_id"], request.translation_file_ids, request.target_languages, agent)
        binding = await _binding_refresh(request.source_binding_project_id, agent)
        preview = inspect_multilingual(roots, binding)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise failure("project_output_selection_invalid", str(exc)) from exc
    plan = agent.agent_registry.create_plan(project_id=metadata["project_id"], kind="probably_stolen_export", dry_run=False,
        execution_args={"source_paths": [str(root) for root in roots], "project_file_ids": request.translation_file_ids,
                        "source_binding_project_id": request.source_binding_project_id,
                        "fingerprint": preview["fingerprint"], "job_id": request.job_id},
        summary="Export selected completed project translations as one independent Mod", inspection=preview)
    return {"plan_id": plan["plan_id"], "expires_at": plan["expires_at"], **preview,
            "requires_approval": True, "allowed_actions": ["approve_overlay_export"]}


async def _binding_refresh(project_id, agent):
    if project_id is None:
        return None
    from scripts.app_settings import SOURCE_DIR
    from scripts.core.services.probably_stolen_binding_refresh import read_project_bindings
    repository = agent.task_state.get_repository()
    if repository and repository.get_project_lock(project_id):
        raise ValueError("Binding source project has an active writer")
    return await read_project_bindings(project_id, agent.project_manager, SOURCE_DIR)
