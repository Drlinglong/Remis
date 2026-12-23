import { useCallback, useEffect, useMemo, useState } from 'react';
import i18n from '../../../i18n/i18n';
import {
  createDescriptionVersion,
  createPublishingWorkspace,
  getPublishingWorkspace,
  generateDescriptionCandidate,
  listDescriptionVersions,
  listPublishingWorkspaces,
  selectDescriptionVersion,
} from './descriptionService';

const EMPTY_EDITOR = { bbcode: '', language: 'zh', parentVersionId: null };

export const useDescriptionWorkspace = ({ projectId, requestedWorkspaceId, refreshBinding }) => {
  const [workspaces, setWorkspaces] = useState([]);
  const [workspace, setWorkspace] = useState(null);
  const [versions, setVersions] = useState([]);
  const [editor, setEditor] = useState(EMPTY_EDITOR);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState('');

  const loadVersions = useCallback(async (selectedWorkspace) => {
    if (!selectedWorkspace) {
      setVersions([]);
      return;
    }
    setVersions(await listDescriptionVersions(selectedWorkspace.workspace_id));
  }, []);

  const selectWorkspace = useCallback(async (workspaceId) => {
    setError('');
    if (!workspaceId) {
      setWorkspace(null);
      setVersions([]);
      setEditor(EMPTY_EDITOR);
      return;
    }
    try {
      setIsLoading(true);
      const selectedWorkspace = await getPublishingWorkspace(workspaceId);
      setWorkspace(selectedWorkspace);
      await loadVersions(selectedWorkspace);
    } catch (loadError) {
      setError(loadError.response?.data?.detail || i18n.t('steam_workshop.workspace_load_failed'));
    } finally {
      setIsLoading(false);
    }
  }, [loadVersions]);

  const refresh = useCallback(async () => {
    setError('');
    try {
      setIsLoading(true);
      const items = await listPublishingWorkspaces({ projectId });
      setWorkspaces(items);
      const targetId = requestedWorkspaceId || items[0]?.workspace_id;
      if (targetId) {
        const selectedWorkspace = await getPublishingWorkspace(targetId);
        setWorkspace(selectedWorkspace);
        await loadVersions(selectedWorkspace);
      } else {
        setWorkspace(null);
        setVersions([]);
      }
    } catch (loadError) {
      setError(loadError.response?.data?.detail || i18n.t('steam_workshop.assets_load_failed'));
    } finally {
      setIsLoading(false);
    }
  }, [loadVersions, projectId, requestedWorkspaceId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const createWorkspace = useCallback(async ({ name, gameId, workshopItemId }) => {
    setError('');
    try {
      setIsSaving(true);
      const created = await createPublishingWorkspace({
        name,
        game_id: gameId || null,
        project_id: projectId || null,
        workshop_item_id: workshopItemId || null,
      });
      setWorkspaces((current) => [...current, created]);
      setWorkspace(created);
      setVersions([]);
      setEditor(EMPTY_EDITOR);
      return created;
    } catch (createError) {
      setError(createError.response?.data?.detail || i18n.t('steam_workshop.workspace_create_failed'));
      return null;
    } finally {
      setIsSaving(false);
    }
  }, [projectId]);

  const saveCandidate = useCallback(async ({ source = 'manual', metadata = {} } = {}) => {
    if (!workspace || !editor.bbcode.trim()) return null;
    setError('');
    try {
      setIsSaving(true);
      const version = await createDescriptionVersion(workspace.workspace_id, {
        bbcode: editor.bbcode,
        language: editor.language,
        source,
        parent_version_id: editor.parentVersionId,
        metadata,
      });
      setVersions((current) => [version, ...current]);
      setEditor((current) => ({ ...current, parentVersionId: version.version_id }));
      return version;
    } catch (saveError) {
      setError(saveError.response?.data?.detail || i18n.t('steam_workshop.candidate_save_failed'));
      return null;
    } finally {
      setIsSaving(false);
    }
  }, [editor, workspace]);

  const chooseVersion = useCallback((version) => {
    setEditor({
      bbcode: version.bbcode,
      language: version.language,
      parentVersionId: version.version_id,
    });
  }, []);

  const adoptVersion = useCallback(async (versionId) => {
    if (!workspace) return false;
    setError('');
    try {
      setIsSaving(true);
      await selectDescriptionVersion(workspace.workspace_id, versionId);
      const updatedWorkspace = await getPublishingWorkspace(workspace.workspace_id);
      setWorkspace(updatedWorkspace);
      await loadVersions(updatedWorkspace);
      return true;
    } catch (selectError) {
      setError(selectError.response?.data?.detail || i18n.t('steam_workshop.version_adopt_failed'));
      return false;
    } finally {
      setIsSaving(false);
    }
  }, [loadVersions, workspace]);

  const generateCandidate = useCallback(async (payload) => {
    if (!workspace) return null;
    setError('');
    try {
      setIsGenerating(true);
      const version = await generateDescriptionCandidate(
        workspace.workspace_id,
        payload,
      );
      setVersions((current) => [version, ...current]);
      setEditor({
        bbcode: version.bbcode,
        language: version.language,
        parentVersionId: version.version_id,
      });
      return version;
    } catch (generateError) {
      if (generateError.response?.status === 409) await (refreshBinding ?? refresh)();
      setError(generateError.response?.data?.detail || i18n.t('steam_workshop.model_generation_failed'));
      return null;
    } finally {
      setIsGenerating(false);
    }
  }, [refresh, refreshBinding, workspace]);

  const currentVersionId = workspace?.current_description_version_id || null;
  const currentVersion = useMemo(
    () => versions.find((version) => version.version_id === currentVersionId) || null,
    [currentVersionId, versions],
  );

  return {
    adoptVersion,
    chooseVersion,
    createWorkspace,
    currentVersion,
    editor,
    error,
    generateCandidate,
    isGenerating,
    isLoading,
    isSaving,
    refresh,
    saveCandidate,
    selectWorkspace,
    setEditor,
    versions,
    workspace,
    workspaces,
  };
};
