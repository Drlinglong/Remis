import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import api from '../utils/api';
import { apiErrorDetail } from '../utils/apiErrorDetail';
import { downloadBlob } from '../utils/downloadBlob';
import { isTerminalTaskStatus } from '../utils/taskStatus';
import { useRequestScope } from './useRequestScope';

export function useTaskDetailController({ taskId, refreshTasks, t }) {
  const [task, setTask] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [mutating, setMutating] = useState(false);
  const [actionError, setActionError] = useState('');
  const taskRef = useRef(null);
  const ownerRef = useRef(taskId);
  const loadsRef = useRef(null);
  const mutationInFlight = useRef(false);
  const { begin, invalidate } = useRequestScope();

  useLayoutEffect(() => {
    invalidate();
    ownerRef.current = taskId;
    loadsRef.current = { issued: 0, settled: 0 };
    taskRef.current = null;
    mutationInFlight.current = false;
    setTask(null);
    setLoading(true);
    setError('');
    setActionError('');
    setMutating(false);
    return () => { loadsRef.current = null; invalidate(); };
  }, [invalidate, taskId]);

  const loadTask = useCallback(async ({ quiet = false } = {}) => {
    const loads = loadsRef.current;
    if (ownerRef.current !== taskId || !loads) return;
    const sequence = ++loads.issued;
    const current = () => loadsRef.current === loads && sequence >= loads.settled;
    if (!quiet) setLoading(true);
    try {
      const response = await api.get(`/api/tasks/${encodeURIComponent(taskId)}`, {
        params: { include_diagnostics: true },
      });
      if (!current()) return;
      loads.settled = sequence;
      const nextTask = response.data;
      // Polling and visibility refreshes must not reopen a finished task.
      if (isTerminalTaskStatus(taskRef.current?.status) && !isTerminalTaskStatus(nextTask?.status)) return;
      taskRef.current = nextTask;
      setTask(nextTask);
      setError('');
    } catch (loadError) {
      if (current()) {
        loads.settled = sequence;
        setError(apiErrorDetail(loadError, t('task_detail.load_error')));
      }
    } finally {
      if (current()) setLoading(false);
    }
  }, [taskId, t]);

  useEffect(() => { loadTask(); }, [loadTask]);

  const mutateArchive = useCallback(async (action) => {
    if (ownerRef.current !== taskId || mutationInFlight.current) return;
    const current = begin('archive');
    mutationInFlight.current = true;
    setMutating(true);
    setActionError('');
    try {
      await api.post(`/api/tasks/${encodeURIComponent(taskId)}/${action}`);
      if (!current()) return;
      await Promise.all([loadTask({ quiet: true }), refreshTasks({ quiet: true })]);
    } catch (actionFailure) {
      if (current()) setActionError(apiErrorDetail(actionFailure, t('task_detail.load_error')));
    } finally {
      if (current()) {
        mutationInFlight.current = false;
        setMutating(false);
      }
    }
  }, [begin, loadTask, refreshTasks, taskId, t]);

  const downloadLog = useCallback(async () => {
    if (ownerRef.current !== taskId || !loadsRef.current) return;
    const current = begin('download');
    setActionError('');
    try {
      const { data } = await api.get(`/api/tasks/${encodeURIComponent(taskId)}/events/export`, {
        params: { include_diagnostics: true },
        responseType: 'blob',
      });
      const safeId = taskId.replace(/[^a-zA-Z0-9._-]+/g, '_').replace(/^[._]+|[._]+$/g, '') || 'task';
      if (current()) downloadBlob(data, `remis-task-${safeId}-events.txt`);
    } catch (failure) {
      if (current()) setActionError(apiErrorDetail(failure, t('task_detail.load_error')));
    }
  }, [begin, taskId, t]);

  return { task, loading, error, loadTask, mutating, mutateArchive, actionError, setActionError, downloadLog };
}
