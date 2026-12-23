import { useCallback, useEffect, useMemo, useState } from 'react';
import i18n from '../../i18n/i18n';

import projectService from '../../services/projectService';
import { useRequestScope } from '../../hooks/useRequestScope';
import { normalizeArrayPayload } from '../../utils/payload';
import {
  getPublishingWorkspace,
  updatePublishingWorkspace,
} from './description/descriptionService';

export function usePublishingWorkspaceDetail(workspaceId) {
  const { begin } = useRequestScope();
  const [workspace, setWorkspace] = useState(null);
  const [projects, setProjects] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    if (!workspaceId) return;
    const current = begin('load');
    const workspaceCurrent = begin('workspace');
    setError('');
    setIsLoading(true);
    try {
      const [loadedWorkspace, projectResponse] = await Promise.all([
        getPublishingWorkspace(workspaceId),
        projectService.getActiveProjects(),
      ]);
      if (!current()) return;
      if (workspaceCurrent()) setWorkspace(loadedWorkspace);
      setProjects(normalizeArrayPayload(
        projectResponse.data,
        ['projects', 'items', 'data', 'results'],
      ));
    } catch (requestError) {
      if (workspaceCurrent()) setError(requestError.response?.data?.detail || i18n.t('steam_workshop.workspace_load_failed'));
    } finally {
      if (current()) setIsLoading(false);
    }
  }, [begin, workspaceId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const updateWorkspace = useCallback(async (values) => {
    if (!workspace || workspace.workspace_id !== workspaceId) return null;
    const current = begin('save');
    setError('');
    setIsSaving(true);
    try {
      const updated = await updatePublishingWorkspace(workspaceId, {
        name: values.name,
        game_id: values.gameId || null,
        project_id: values.projectId || null,
        workshop_item_id: values.workshopItemId || null,
      });
      if (!current()) return null;
      // A completed save supersedes any workspace read already in flight.
      begin('workspace');
      setWorkspace(updated);
      return updated;
    } catch (requestError) {
      if (current()) setError(requestError.response?.data?.detail || i18n.t('steam_workshop.workspace_update_failed'));
      return null;
    } finally {
      if (current()) setIsSaving(false);
    }
  }, [begin, workspace, workspaceId]);

  const projectName = useMemo(
    () => projects.find((project) => project.project_id === workspace?.project_id)?.name || '',
    [projects, workspace?.project_id],
  );

  return {
    error,
    isLoading,
    isSaving,
    projectName,
    projects,
    refresh,
    updateWorkspace,
    workspace,
  };
}
