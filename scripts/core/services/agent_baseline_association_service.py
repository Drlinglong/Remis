"""Associate an approved project's legacy archive through the product service."""
from scripts.core.repositories.archive_identity_lookup import exact_archive_id


async def associate_baseline(project_id, project, project_manager):
    manager = project_manager.archive_service.archive_manager
    exact = exact_archive_id(manager, project["name"])
    linked = manager.get_mod_id_by_remote_id(project_id)
    if not linked and not exact:
        raise ValueError("baseline_not_found")
    if linked and exact and linked != exact:
        raise ValueError("baseline_identity_conflict")
    return await project_manager.check_project_archive(project_id)
