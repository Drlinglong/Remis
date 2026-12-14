"""Governed preparation of embedded resources and reviewed hard-coded text."""
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from scripts.core.services import probably_stolen_preparation as service

router = APIRouter(prefix="/api/agent/probably-stolen/managed", tags=["Agent API"])


class InspectRequest(BaseModel):
    folder_path: str


class PreparePlanRequest(BaseModel):
    scan_id: str
    name: str = Field(min_length=1, max_length=200)
    source_language: str
    selected_entry_ids: list[str] = Field(min_length=1, max_length=20000)
    static_roots: list[dict] = Field(default_factory=list, max_length=100)
    author_catalog: bool = False


class PrepareRequest(BaseModel):
    plan_id: str
    approved: bool = False


def error(exc):
    return HTTPException(409, detail={"code": "managed_preparation_blocked", "message": str(exc)})


@router.post("/inspect")
def inspect(request: InspectRequest):
    from scripts.routers import agent
    root = agent._validate_agent_import_path(request.folder_path)["folder_path"]
    try:
        return service.scan_summary(service.scan_source(Path(root)))
    except (OSError, ValueError) as exc:
        raise error(exc) from exc


@router.get("/inspections/{scan_id}")
def inspect_page(scan_id: str, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
                 view: Literal["entries", "static_roots", "resource_readers"] = "entries",
                 assembly: str | None = None, status: Literal["recommended", "review", "excluded"] | None = None):
    try:
        return service.scan_summary(service.read_scan(scan_id), offset, limit, view=view, assembly=assembly, status=status)
    except (OSError, ValueError) as exc:
        raise error(exc) from exc


@router.post("/prepare/plan")
def plan(request: PreparePlanRequest):
    from scripts.routers import agent
    from scripts.core.game_adapters.probably_stolen import LOCALES
    try:
        if request.source_language not in LOCALES:
            raise ValueError("Unsupported source language")
        scan = service.read_scan(request.scan_id)
        service.verify_scan(scan)
        bindings = service.build_bindings(scan, request.selected_entry_ids, request.static_roots)
        if request.author_catalog:
            from scripts.core.services.probably_stolen_author_catalog import apply_author_catalog
            bindings = apply_author_catalog(scan, bindings)
        record = agent.agent_registry.create_plan(project_id=None, kind="probably_stolen_prepare", dry_run=False,
            execution_args=request.model_dump(), summary="Prepare reviewed CLR text as a managed translation project",
            inspection={"selected": len(request.selected_entry_ids), "unselected": bindings["unselected_count"]})
        return {"plan_id": record["plan_id"], "expires_at": record["expires_at"],
                "selected_entry_count": len(request.selected_entry_ids), "unselected_count": bindings["unselected_count"],
                "translation_unit_count": len({e["id"] for a in bindings["assemblies"] for e in a["entries"]}),
                "author_catalog": request.author_catalog,
                "risk": {"paid_calls": False, "modifies_source": False, "copies_source_dlls": False,
                         "runtime_capabilities": ["files", "reflection-external", "dynamic-code"],
                         "initialization_cached_text": "requires_explicit_static_roots_or_restart_before_original_initialization",
                         "static_field_reads_can_initialize_types": bool(request.static_roots)},
                "allowed_actions": ["approve_managed_preparation"]}
    except (OSError, ValueError) as exc:
        raise error(exc) from exc


@router.post("/prepare")
async def prepare(request: PrepareRequest):
    from scripts.routers import agent
    try:
        plan = agent.agent_registry.consume_plan(request.plan_id, approved=request.approved)
    except (KeyError, TimeoutError, RuntimeError, PermissionError) as exc:
        raise error(exc) from exc
    try:
        if plan.get("kind") != "probably_stolen_prepare":
            raise ValueError("Wrong plan type")
        args = plan["execution_args"]
        scan = service.read_scan(args["scan_id"])
        bindings = service.build_bindings(scan, args["selected_entry_ids"], args["static_roots"])
        if args.get("author_catalog"):
            from scripts.core.services.probably_stolen_author_catalog import apply_author_catalog
            bindings = apply_author_catalog(scan, bindings)
        result = await service.prepare_project(scan, bindings, args["name"], args["source_language"], agent.project_manager)
        agent.agent_registry.record_event("probably_stolen_prepared", plan_id=request.plan_id,
                                         project_id=result["project"].get("project_id"), selected_entry_count=result["selected_entry_count"])
        return {**result, "allowed_actions": ["create_translation_plan"]}
    except (OSError, ValueError, KeyError) as exc:
        agent.agent_registry.release_plan(request.plan_id)
        raise error(exc) from exc
