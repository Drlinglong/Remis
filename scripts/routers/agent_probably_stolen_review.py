"""Internal terminology review and explicit reuse through existing proofreading records."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/agent/probably-stolen", tags=["Agent API"])


class ReviewRequest(BaseModel):
    project_id: str
    file_id: str
    keys: list[str] = Field(min_length=1, max_length=60)
    glossary_ids: list[int] = Field(min_length=1, max_length=10)
    api_provider: str
    model: str
    approved: bool = False


class SourceFile(BaseModel):
    project_id: str
    file_id: str


class ReuseRequest(BaseModel):
    project_id: str
    language: str
    sources: list[SourceFile] = Field(min_length=1, max_length=10)
    approved: bool = False


async def require_project(project_id, approved):
    from scripts.shared.services import project_manager
    from scripts.shared import task_state
    if not approved:
        raise HTTPException(409, "Explicit approval required")
    project = await project_manager.get_project(project_id)
    if not project or project.get("game_id") != "probably_stolen":
        raise HTTPException(400, "Probably Stolen project required")
    repository = task_state.get_repository()
    if repository and repository.get_project_lock(project_id):
        raise HTTPException(409, "Project has an active writer")
    return project


async def translation_document(project_id, file_id):
    from scripts.routers.proofreading import _require_translation_file
    from scripts.shared.services import proofreading_service
    await _require_translation_file(project_id, file_id)
    return await proofreading_service.get_proofread_data(project_id, file_id)


@router.post("/terminology-review")
async def review(request: ReviewRequest):
    from scripts.core.services.probably_stolen_proofread_review import review_document
    project = await require_project(request.project_id, request.approved)
    document = await translation_document(request.project_id, request.file_id)
    return await review_document(project, document, request.keys, request.glossary_ids,
                                 request.api_provider, request.model)


@router.post("/reuse-reviewed")
async def reuse(request: ReuseRequest):
    from scripts.core.services.probably_stolen_reuse import save_seed
    project = await require_project(request.project_id, request.approved)
    documents = []
    for source in request.sources:
        origin = await require_project(source.project_id, True)
        if origin.get("source_language") != project.get("source_language"):
            raise HTTPException(400, "Source language mismatch")
        document = await translation_document(source.project_id, source.file_id)
        if document["target_language"] != request.language:
            raise HTTPException(400, "Target language mismatch")
        documents.append(document)
    return save_seed(project["source_path"], request.language, documents)
