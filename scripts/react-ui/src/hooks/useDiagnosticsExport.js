import { useState } from 'react';
import { invoke, isTauri } from '@tauri-apps/api/core';
import api from '../utils/api';
import { downloadBlob } from '../utils/downloadBlob';
import { useRequestScope } from './useRequestScope';

export const DIAGNOSTICS_CATEGORIES = ['environment', 'events', 'usage', 'texts', 'payloads', 'prompts'];
export const PAYLOAD_DEPENDENCIES = ['usage', 'texts', 'prompts'];

export function useDiagnosticsExport() {
  const { begin, invalidate } = useRequestScope();
  const [session, setSession] = useState(null);

  const open = async () => {
    const current = begin('tasks');
    setSession({ tasks: [], categories: [], loading: true });
    try {
      const { data } = await api.get('/api/diagnostics/tasks', { silent: true });
      const tasks = [...data.tasks].sort((a, b) => Date.parse(b.started_at) - Date.parse(a.started_at));
      if (current()) {
        setSession({
          tasks,
          taskId: tasks[0]?.id,
          categories: tasks.length ? DIAGNOSTICS_CATEGORIES : ['environment'],
        });
      }
    } catch {
      if (current()) setSession({ tasks: [], categories: ['environment'], taskListFailed: true });
    }
  };

  const close = () => {
    invalidate();
    setSession(null);
  };

  const selectTask = (taskId) => {
    setSession((previous) => ({ ...previous, taskId, result: null }));
  };

  const toggleCategory = (category, checked) => {
    setSession((previous) => {
      const categories = new Set(previous.categories);
      if (checked) categories.add(category);
      else categories.delete(category);
      if (!PAYLOAD_DEPENDENCIES.every((key) => categories.has(key))) categories.delete('payloads');
      return { ...previous, categories: DIAGNOSTICS_CATEGORIES.filter((key) => categories.has(key)), result: null };
    });
  };

  const exportZip = async () => {
    const { taskId, categories, loading, exporting } = session;
    const hasTaskCategories = categories.some((category) => category !== 'environment');
    if (loading || exporting || !categories.length || (hasTaskCategories && !taskId)) return;
    const current = begin('export');
    setSession({ ...session, exporting: true, result: null });
    let result = null;
    try {
      const request = hasTaskCategories ? { categories, task_id: taskId } : { categories };
      const { data } = await api.post('/api/diagnostics/export', request, { responseType: 'blob', silent: true });
      if (!current()) return;
      if (data.type !== 'application/zip' || !data.size) throw new Error('unexpected_response');
      if (isTauri()) {
        const contents = await data.arrayBuffer();
        if (!current()) return;
        if (await invoke('save_diagnostics_zip', contents)) result = 'saved';
      } else {
        downloadBlob(data, 'remis-diagnostics.zip');
        result = 'download_started';
      }
    } catch (error) {
      result = error === 'destination_exists' ? 'destination_exists' : 'export_failed';
    } finally {
      if (current()) setSession({ ...session, exporting: false, result });
    }
  };

  return { session, open, close, selectTask, toggleCategory, exportZip };
}
