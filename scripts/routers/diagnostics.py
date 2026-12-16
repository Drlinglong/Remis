"""Manual, local-only download. No remote destination or arbitrary file paths."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.background import BackgroundTask

from scripts.core.diagnostic_export import build_archive
from scripts.core.translation_diagnostics import list_tasks


def _local(request: Request):
    origin = request.headers.get("origin")
    if origin and origin not in {
        "tauri://localhost", "http://tauri.localhost", "https://tauri.localhost",
        "http://127.0.0.1:5174", "http://localhost:5174", str(request.base_url).rstrip("/"),
    }:
        raise HTTPException(403, "Untrusted diagnostic origin")
    if request.url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise HTTPException(403, "Local access only")


router = APIRouter(prefix="/api/diagnostics", dependencies=[Depends(_local)])


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str | None = None
    categories: list[str] = Field(min_length=1, max_length=6)


@router.get("/tasks")
def diagnostic_tasks(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"tasks": list_tasks()}


def _chunks(stream):
    with stream:
        while chunk := stream.read(1024 * 128):
            yield chunk


@router.post("/export")
def export_diagnostics(request: ExportRequest):
    try:
        stream = build_archive(request.categories, request.task_id)
    except ValueError:
        raise HTTPException(400, "Invalid diagnostic selection") from None
    except FileNotFoundError:
        raise HTTPException(404, "Task not found") from None
    except OSError:
        raise HTTPException(500, "Cannot prepare diagnostic archive") from None
    return StreamingResponse(_chunks(stream), media_type="application/zip",
                             background=BackgroundTask(stream.close), headers={
                                 "Content-Disposition": 'attachment; filename="Remis-diagnostics.zip"',
                                 "Cache-Control": "no-store",
                             })
