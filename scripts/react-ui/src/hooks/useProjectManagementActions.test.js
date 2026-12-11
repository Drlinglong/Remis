import { act, renderHook } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';

const { deleteProject, error } = vi.hoisted(() => ({ deleteProject: vi.fn(), error: vi.fn() }));

vi.mock('@tauri-apps/plugin-dialog', () => ({ open: vi.fn() }));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key, options) => (options?.detail ? `${key}:${options.detail}` : key),
    i18n: { language: 'en' },
  }),
}));
vi.mock('../services/notificationService', () => ({ default: { error, success: vi.fn(), info: vi.fn() } }));
vi.mock('../services/projectService', () => ({ default: { deleteProject } }));

import { useProjectManagementActions } from './useProjectManagementActions';

const renderActions = () => renderHook(() => useProjectManagementActions({
  fetchProjects: vi.fn(),
  notificationStyle: 'minimal',
  selectedProject: { project_id: 'p1' },
  setSelectedProjectId: vi.fn(),
}));

beforeEach(() => {
  deleteProject.mockReset();
  error.mockReset();
});

it('explains that the Mod Archive must be removed before deleting the project', async () => {
  deleteProject.mockRejectedValue({ response: { status: 409, data: { detail: 'Remove archive' } } });
  const { result } = renderActions();
  act(() => result.current.setDeleteModalOpen(true));
  await act(() => result.current.handleDeleteForever());
  expect(error).toHaveBeenCalledWith('project_management.delete_context_archive_required', 'minimal');
  expect(result.current.deleteModalOpen).toBe(false);
});

it('keeps the dialog open and shows the server reason for other failures', async () => {
  deleteProject.mockRejectedValue({ response: { status: 500, data: { detail: 'disk busy' } } });
  const { result } = renderActions();
  act(() => result.current.setDeleteModalOpen(true));
  await act(() => result.current.handleDeleteForever());
  expect(error).toHaveBeenCalledWith('project_management.delete_failed:disk busy', 'minimal');
  expect(result.current.deleteModalOpen).toBe(true);
});
