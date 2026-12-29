"""Reuse file discovery during one proofreading read or edit phase."""

from asyncio import Task, current_task
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps


@dataclass
class _ManifestScope:
    project_manager: object
    project_id: str
    task: Task
    parameters: dict | None = None
    manifest: dict | None = None


_current_scope: ContextVar[_ManifestScope | None] = ContextVar("project_manifest_scope", default=None)


def _scope_for(manager, project_id):
    scope = _current_scope.get()
    if (
        scope is not None and scope.project_manager is manager
        and scope.project_id == project_id and scope.task is current_task()
    ):
        return scope
    return None


def reuse_project_files(method):
    """Share a discovery snapshot only within this task and project."""
    @wraps(method)
    async def scoped(service, project_id, *args, **kwargs):
        manager = service.project_manager
        if _scope_for(manager, project_id) is not None:
            return await method(service, project_id, *args, **kwargs)
        token = _current_scope.set(_ManifestScope(manager, project_id, current_task()))
        try:
            return await method(service, project_id, *args, **kwargs)
        finally:
            _current_scope.reset(token)

    return scoped


def discover_project_files(manager, *, reuse, **parameters):
    """Reuse only after the caller has re-read the project and discovery configuration."""
    scope = _scope_for(manager, parameters["project_id"])
    if reuse and scope is not None and scope.parameters == parameters:
        return scope.manifest

    manifest = manager.file_service.discover_files(**parameters)
    if scope is not None:
        scope.parameters = parameters
        scope.manifest = manifest
    return manifest
