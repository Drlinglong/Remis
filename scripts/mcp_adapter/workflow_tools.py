"""Explicit MCP workflow operations; all requests use governed localhost transport."""
import re
from urllib.parse import urlencode
from typing import Literal
from mcp.types import CallToolResult, TextContent
from scripts.mcp_adapter.client import AgentApiFailure
from scripts.mcp_adapter.models import AdapterError, AdapterResult


class WorkflowTools:
    async def remis_inspect_managed_mod(self, folder_path: str) -> AdapterResult[dict]:
        """Read declared DLL JSON resources and IL strings without executing Mod code. Review candidates before preparation."""
        return await self._workflow_request("inspect_managed_mod", "POST", "/probably-stolen/managed/inspect",
                                            {"folder_path": folder_path})

    async def remis_managed_candidates(self, scan_id: str, offset: int = 0, limit: int = 100,
            view: Literal["entries", "static_roots", "resource_readers"] = "entries",
            assembly: str | None = None, status: Literal["recommended", "review", "excluded"] | None = None) -> AdapterResult[dict]:
        """Page static inspection evidence, filtering by assembly and candidate status."""
        if not re.fullmatch(r"[0-9a-f]{32}", scan_id):
            return AdapterResult(ok=False, operation="managed_candidates", error=AdapterError(code="invalid_scan_id", message="Use the inspection scan ID"))
        query = urlencode({k: v for k, v in {"offset": offset, "limit": limit, "view": view,
                                            "assembly": assembly, "status": status}.items() if v is not None})
        return await self._workflow_request("managed_candidates", "GET", f"/probably-stolen/managed/inspections/{scan_id}?{query}")

    async def remis_plan_managed_project(self, scan_id: str, name: str, source_language: str,
            selected_entry_ids: list[str], static_roots: list[dict] | None = None) -> AdapterResult[dict]:
        """Plan isolated text preparation. Static roots are optional reviewed field tokens; reading them at runtime can initialize types."""
        return await self._workflow_request("plan_managed_project", "POST", "/probably-stolen/managed/prepare/plan",
            {"scan_id": scan_id, "name": name, "source_language": source_language,
             "selected_entry_ids": selected_entry_ids, "static_roots": static_roots or []})

    async def remis_prepare_managed_project(self, plan_id: str, approved: bool = False) -> AdapterResult[dict]:
        """Create a translation project from reviewed embedded text. No paid calls, original DLL copying or installation."""
        return await self._workflow_request("prepare_managed_project", "POST", "/probably-stolen/managed/prepare",
                                            {"plan_id": plan_id, "approved": approved})

    async def _workflow_request(self, operation, method, path, payload=None):
        try:
            preflight, data = await self.api.governed_request(method, path, **({"json": payload} if payload is not None else {}))
            return AdapterResult(ok=True, operation=operation, data=data, preflight=preflight)
        except AgentApiFailure as exc:
            result = AdapterResult(ok=False, operation=operation, error=exc.error)
            return CallToolResult(content=[TextContent(type="text", text=result.model_dump_json())],
                                  structuredContent=result.model_dump(mode="json"), isError=True)

    async def remis_inspect_mod(self, folder_path: str, game_id: str = "probably_stolen",
                                source_language: str = "en") -> AdapterResult[dict]:
        """Inspect one Mod root, native resources and unresolved text coverage. No translation."""
        return await self._workflow_request("inspect_mod", "POST", "/projects/inspect",
            {"folder_path": folder_path, "game_id": game_id, "source_language": source_language})

    async def remis_plan_project(self, name: str, folder_path: str, game_id: str = "probably_stolen",
                                 source_language: str = "en", import_mode: Literal["copy", "reference"] = "copy") -> AdapterResult[dict]:
        """Prepare a managed import plan. Prefer an isolated copy for Workshop Mods."""
        return await self._workflow_request("plan_project", "POST", "/projects/plan",
            {"name": name, "folder_path": folder_path, "game_id": game_id,
             "source_language": source_language, "import_mode": import_mode})

    async def remis_create_project(self, plan_id: str, approved: bool = False) -> AdapterResult[dict]:
        """Create the reviewed managed project only with the user's preparation authorization."""
        return await self._workflow_request("create_project", "POST", "/projects",
                                            {"plan_id": plan_id, "approved": approved})

    async def remis_job_artifacts(self, job_id: str,
                                  view: Literal["validation", "export-preview"] = "validation") -> AdapterResult[dict]:
        """Read job validation or output preview; neither exports nor deploys files."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", job_id):
            return AdapterResult(ok=False, operation="job_artifacts", error=AdapterError(code="invalid_job_id", message="Use the job ID returned by Remis"))
        return await self._workflow_request("job_artifacts", "GET", f"/jobs/{job_id}/{view}")

    async def remis_plan_native_overlay_export(self, job_id: str,
                                               output_folder_name: str | None = None,
                                               target_language: str | None = None) -> AdapterResult[dict]:
        """Preview an independent Probably Stolen translation Mod ZIP bound to validated files."""
        return await self._workflow_request("plan_native_overlay_export", "POST", "/probably-stolen/export/plan",
                                            {"job_id": job_id, "output_folder_name": output_folder_name,
                                             "target_language": target_language})

    async def remis_export_native_overlay(self, plan_id: str, approved: bool = False) -> AdapterResult[dict]:
        """Export an approved translation companion ZIP to enable with the original Mod. No deployment."""
        return await self._workflow_request("export_native_overlay", "POST", "/probably-stolen/export",
                                            {"plan_id": plan_id, "approved": approved})
