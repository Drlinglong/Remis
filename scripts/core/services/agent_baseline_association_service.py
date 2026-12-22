"""Associate an approved project's legacy archive through the product service."""
from scripts.core.repositories.archive_identity_lookup import project_archive_identity


async def associate_baseline(project_id, project, project_manager):
    manager = project_manager.archive_service.archive_manager
    linked, exact, conflict = project_archive_identity(manager, project_id, project["name"])
    if not linked and not exact:
        raise ValueError("baseline_not_found")
    if conflict:
        raise ValueError("baseline_identity_conflict")
    return await project_manager.check_project_archive(project_id)
