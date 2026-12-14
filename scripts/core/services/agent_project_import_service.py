"""Record the approved-workflow proposal for a validated project source."""

from scripts.core.services.project_import_policy import ProjectSourceBlockedError, project_import_blockers
from scripts.schemas.agent import AgentProjectPlanRequest, AgentProjectPlanResponse


def build_project_import_plan(
    request: AgentProjectPlanRequest, inspection: dict, name: str, registry,
) -> AgentProjectPlanResponse:
    blockers = project_import_blockers(inspection["game_support"])
    if blockers:
        raise ProjectSourceBlockedError(blockers)
    summary = f"Create Remis project '{name}' using {request.import_mode} import mode."
    record = registry.create_plan(
        project_id=None,
        execution_args={
            "name": name,
            "folder_path": inspection["folder_path"],
            "game_id": request.game_id,
            "source_language": request.source_language.value,
            "import_mode": request.import_mode,
            "game_version": request.game_version,
        },
        dry_run=False,
        summary=summary,
        kind="project_import",
        inspection=inspection,
    )
    return AgentProjectPlanResponse(
        plan_id=record["plan_id"],
        status="awaiting_approval",
        inspection=inspection,
        risk={
            "writes_database": True,
            "copies_files": request.import_mode == "copy",
            "modifies_source_folder": False,
            "starts_translation": False,
        },
        summary=summary,
        allowed_actions=["approve_create_project"],
        expires_at=record["expires_at"],
    )
