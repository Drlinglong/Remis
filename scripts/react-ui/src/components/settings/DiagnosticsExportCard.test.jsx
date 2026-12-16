import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MantineProvider } from '@mantine/core';
import { invoke, isTauri } from '@tauri-apps/api/core';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from '../../utils/api';
import { downloadBlob } from '../../utils/downloadBlob';
import DiagnosticsExportCard from './DiagnosticsExportCard';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key, options) => options?.defaultValue || key,
    i18n: { language: 'en' },
  }),
}));
vi.mock('../../utils/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));
vi.mock('../../utils/downloadBlob', () => ({ downloadBlob: vi.fn() }));
vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn(), isTauri: vi.fn() }));

const tasks = [
  { id: 'older', started_at: '2026-12-12T00:00:00Z', status: 'completed' },
  { id: 'newest', started_at: '2026-12-16T00:00:00Z', status: 'failed' },
];
const categories = ['environment', 'events', 'usage', 'texts', 'payloads', 'prompts'];
const zip = new Blob(['diagnostic data'], { type: 'application/zip' });
const zipBytes = Uint8Array.from([80, 75, 3, 4]).buffer;
const requestOptions = { responseType: 'blob', silent: true };
const checkbox = (category) => screen.getByRole('checkbox', { name: `diagnostics_export.items.${category}.label` });
const saveButton = () => screen.getByRole('button', { name: 'diagnostics_export.save' });

function openExport() {
  render(<MantineProvider><DiagnosticsExportCard /></MantineProvider>);
  expect(api.get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'diagnostics_export.open' }));
}

describe('DiagnosticsExportCard', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.get.mockResolvedValue({ data: { tasks } });
    api.post.mockResolvedValue({ data: zip });
    isTauri.mockReturnValue(false);
  });

  it('defaults to the latest task and all categories, but exports the task selected at save', async () => {
    openExport();
    const task = await screen.findByRole('combobox', { name: 'diagnostics_export.task' });

    expect(task).toHaveValue('newest');
    expect(screen.getByText('diagnostics_export.privacy')).toBeInTheDocument();
    for (const category of categories) expect(checkbox(category)).toBeChecked();
    fireEvent.change(task, { target: { value: 'older' } });
    fireEvent.click(saveButton());

    await waitFor(() => expect(downloadBlob).toHaveBeenCalledWith(zip, 'remis-diagnostics.zip'));
    expect(api.post).toHaveBeenCalledWith('/api/diagnostics/export', { categories, task_id: 'older' }, requestOptions);
  });

  it.each(['texts', 'prompts', 'usage'])('excludes full model messages when %s is removed', async (category) => {
    openExport();
    await screen.findByRole('combobox', { name: 'diagnostics_export.task' });

    fireEvent.click(checkbox(category));
    expect(checkbox('payloads')).not.toBeChecked();
    expect(checkbox('payloads')).toBeDisabled();
    fireEvent.click(saveButton());

    await screen.findByText('diagnostics_export.download_started');
    expect(api.post).toHaveBeenCalledWith('/api/diagnostics/export', {
      categories: categories.filter((key) => key !== category && key !== 'payloads'),
      task_id: 'newest',
    }, requestOptions);
    fireEvent.click(checkbox(category));
    expect(checkbox('payloads')).toBeEnabled();
    expect(checkbox('payloads')).not.toBeChecked();
  });

  it('exports only environment information without a task ID if the task list cannot load', async () => {
    api.get.mockRejectedValueOnce(new Error('unavailable'));
    openExport();

    await screen.findByText('diagnostics_export.tasks_failed');
    expect(checkbox('environment')).toBeChecked();
    expect(checkbox('events')).toBeDisabled();
    fireEvent.click(saveButton());

    await screen.findByText('diagnostics_export.download_started');
    expect(api.post).toHaveBeenCalledWith('/api/diagnostics/export', { categories: ['environment'] }, requestOptions);
  });

  it('uses desktop binary IPC and keeps the export open when the save dialog is canceled', async () => {
    isTauri.mockReturnValue(true);
    invoke.mockResolvedValueOnce(false).mockResolvedValueOnce(true);
    api.post.mockResolvedValue({
      data: { type: 'application/zip', size: 4, arrayBuffer: vi.fn().mockResolvedValue(zipBytes) },
    });
    openExport();
    await screen.findByRole('combobox', { name: 'diagnostics_export.task' });

    fireEvent.click(saveButton());
    await waitFor(() => expect(saveButton()).toBeEnabled());

    expect(invoke).toHaveBeenCalledWith('save_diagnostics_zip', zipBytes);
    expect(downloadBlob).not.toHaveBeenCalled();
    expect(screen.queryByText('diagnostics_export.saved')).not.toBeInTheDocument();
    fireEvent.click(saveButton());
    expect(await screen.findByText('diagnostics_export.saved')).toBeInTheDocument();
  });

  it('does not pass a non-ZIP API response to the user as a download', async () => {
    api.post.mockResolvedValueOnce({ data: new Blob(['{}'], { type: 'application/json' }) });
    openExport();
    await screen.findByRole('combobox', { name: 'diagnostics_export.task' });
    fireEvent.click(saveButton());

    expect(await screen.findByText('diagnostics_export.export_failed')).toBeInTheDocument();
    expect(downloadBlob).not.toHaveBeenCalled();
    expect(invoke).not.toHaveBeenCalled();
  });
});
