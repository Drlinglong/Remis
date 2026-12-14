"""Explicit local installation of Remis-owned companion exports, never original Mods."""
import hashlib
import json
import re
import zipfile
from pathlib import Path, PurePosixPath

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from scripts.core.services.agent_game_output_service import _path_has_reparse

router = APIRouter(prefix="/api/agent/probably-stolen/install", tags=["Agent API"])


class InstallPlan(BaseModel):
    export_path: str
    mods_directory: str
    replace_existing: bool = False


class Install(BaseModel):
    plan_id: str
    approved: bool = False


def inspect(request, agent):
    export = Path(request.export_path).absolute()
    allowed = Path(agent.DEST_DIR).resolve() / "probably-stolen-exports"
    if export.parent != allowed or export.suffix != ".zip" or _path_has_reparse(allowed, Path(export.name)):
        raise ValueError("Select a Remis companion export ZIP")
    mods = Path(request.mods_directory).absolute()
    if mods.name != "Mods" or not (mods.parent / "Probably Stolen.exe").is_file() or not mods.is_dir():
        raise ValueError("Select the installed Probably Stolen/Mods directory")
    if _path_has_reparse(mods.parent, Path(mods.name)):
        raise ValueError("Linked Mods directory is unsupported")
    with zipfile.ZipFile(export) as archive:
        names = archive.namelist()
        if not names or len(names) != len(set(names)) or sum(i.file_size for i in archive.infolist()) > 64 * 1024 * 1024:
            raise ValueError("Invalid companion archive")
        ids = {PurePosixPath(n).parts[0] for n in names}
        if len(ids) != 1:
            raise ValueError("Expected one companion directory")
        mod_id = next(iter(ids))
        if not re.fullmatch(r"remis\.translation\.[0-9a-f]{24}", mod_id):
            raise ValueError("Not a Remis companion ID")
        metadata = json.loads(archive.read(mod_id + "/remis-export.json"))
        if set(names) != {mod_id + "/" + p for p in metadata["package_files"]}:
            raise ValueError("Archive differs from declared export files")
        for info in archive.infolist():
            if "\\" in info.filename or ":" in info.filename or ".." in PurePosixPath(info.filename).parts or info.filename.startswith("/"):
                raise ValueError("Unsafe archive path")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Archive links are unsupported")
        runtime = archive.read(mod_id + "/" + metadata["runtime_binary"])
        if hashlib.sha256(runtime).hexdigest() != metadata["runtime_sha256"]:
            raise ValueError("Runtime checksum mismatch")
    target = mods / mod_id
    previous = None
    if target.exists():
        if not request.replace_existing:
            raise ValueError("Companion destination already exists; no implicit overwrite")
        from scripts.core.services.probably_stolen_install_update import installed_snapshot
        previous = installed_snapshot(target, mod_id, metadata["source_mod_id"])
    elif request.replace_existing:
        raise ValueError("Select an existing companion for an update")
    return {"export_path": str(export), "destination": str(target),
            "sha256": hashlib.sha256(export.read_bytes()).hexdigest(), "mod_id": mod_id,
            "source_mod_id": metadata["source_mod_id"], "files": metadata["package_files"],
            "runtime_capabilities": metadata["runtime_capabilities"], "existing_tree_sha256": previous}


@router.post("/plan")
def plan(request: InstallPlan):
    from scripts.routers import agent
    try:
        preview = inspect(request, agent)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        raise HTTPException(409, str(exc)) from exc
    record = agent.agent_registry.create_plan(project_id=None, kind="probably_stolen_install", dry_run=False,
        execution_args={**request.model_dump(), "sha256": preview["sha256"],
                        "existing_tree_sha256": preview["existing_tree_sha256"]},
        summary="Install a new independent translation companion alongside the original Mod", inspection=preview)
    return {**preview, "plan_id": record["plan_id"], "overwrites": request.replace_existing,
            "retains_backup": request.replace_existing, "allowed_actions": ["approve_install"]}


@router.post("")
def install(request: Install):
    from scripts.routers import agent
    try:
        record = agent.agent_registry.consume_plan(request.plan_id, approved=request.approved)
        if record["kind"] != "probably_stolen_install":
            raise ValueError("Wrong plan type")
        args = record["execution_args"]
        preview = inspect(InstallPlan(**args), agent)
        if preview["sha256"] != args["sha256"]:
            raise ValueError("Export changed since preview")
        if preview["existing_tree_sha256"] != args.get("existing_tree_sha256"):
            raise ValueError("Installed companion changed since preview")
        from scripts.core.services.probably_stolen_install_update import deploy_package
        deployment = deploy_package(preview)
        result = {**preview, "status": "completed", "deployed": True, "runtime_verified": False,
                  **deployment, "allowed_actions": ["manual_in_game_check"]}
        agent.agent_registry.record_event("probably_stolen_installed", **result)
        return result
    except (OSError, ValueError, KeyError, RuntimeError, PermissionError) as exc:
        raise HTTPException(409, str(exc)) from exc
