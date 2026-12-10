import { act, renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from '../utils/api';
import { downloadBlob } from '../utils/downloadBlob';
import { useTaskDetailController } from './useTaskDetailController';

vi.mock('../utils/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));
vi.mock('../utils/downloadBlob', () => ({ downloadBlob: vi.fn() }));
const t = (key) => key;
const deferred = () => {
  let resolve, reject;
  const promise = new Promise((ok, fail) => { resolve = ok; reject = fail; });
  return { promise, resolve, reject };
};
const running = { task_id: 'A', status: 'running' };

describe('task detail request ownership', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.get.mockResolvedValue({ data: running });
    api.post.mockResolvedValue({});
  });

  const ready = async () => {
    const refreshTasks = vi.fn().mockResolvedValue(undefined);
    const hook = renderHook(({ taskId }) => useTaskDetailController({ taskId, refreshTasks, t }), {
      initialProps: { taskId: 'A' },
    });
    await waitFor(() => expect(hook.result.current.task).toEqual(running));
    return { ...hook, refreshTasks };
  };

  it('ignores reverse poll responses and never reopens a terminal task', async () => {
    const { result } = await ready();
    const old = deferred();
    api.get.mockReturnValueOnce(old.promise);
    let pending;
    act(() => { pending = result.current.loadTask({ quiet: true }); });
    api.get.mockResolvedValue({ data: { ...running, status: 'completed' } });
    await act(async () => { await result.current.loadTask({ quiet: true }); });
    await act(async () => { old.resolve({ data: running }); await pending; });
    expect(result.current.task.status).toBe('completed');
    api.get.mockResolvedValue({ data: running });
    await act(async () => { await result.current.loadTask({ quiet: true }); });
    expect(result.current.task.status).toBe('completed');
  });

  it('ignores old errors after a route switch and clears the old task during loading', async () => {
    const hook = await ready();
    const old = deferred(), next = deferred();
    api.get.mockReturnValueOnce(old.promise);
    let pending;
    act(() => { pending = hook.result.current.loadTask(); });
    api.get.mockReturnValueOnce(next.promise);
    hook.rerender({ taskId: 'B' });
    expect(hook.result.current.task).toBeNull();
    await act(async () => { old.reject(new Error('old failure')); await pending; });
    expect(hook.result.current.error).toBe('');
    expect(hook.result.current.loading).toBe(true);
    await act(async () => next.resolve({ data: { task_id: 'B', status: 'completed' } }));
    expect(hook.result.current.task.task_id).toBe('B');
  });

  it('applies a successful terminal poll even while the next poll is pending', async () => {
    const { result } = await ready();
    const slow = deferred(), next = deferred();
    api.get.mockReturnValueOnce(slow.promise).mockReturnValueOnce(next.promise);
    let first, second;
    act(() => {
      first = result.current.loadTask({ quiet: true });
      second = result.current.loadTask({ quiet: true });
    });
    await act(async () => {
      slow.resolve({ data: { ...running, status: 'completed' } });
      await first;
    });
    expect(result.current.task.status).toBe('completed');
    await act(async () => { next.resolve({ data: running }); await second; });
    expect(result.current.task.status).toBe('completed');
  });

  it('downloads the response from the API client as a diagnostic log', async () => {
    const { result } = await ready();
    const blob = new Blob(['diagnostics'], { type: 'text/plain' });
    api.get.mockResolvedValueOnce({ data: blob });
    await act(async () => { await result.current.downloadLog(); });
    expect(api.get).toHaveBeenLastCalledWith('/api/tasks/A/events/export', {
      params: { include_diagnostics: true }, responseType: 'blob',
    });
    expect(downloadBlob).toHaveBeenCalledWith(blob, 'remis-task-A-events.txt');
  });

  it.each(['archive', 'restore'])('refreshes after %s and reports failures without leaking a rejection', async (action) => {
    const { result, refreshTasks } = await ready();
    api.post.mockRejectedValueOnce({ response: { data: { detail: [{ loc: ['body', 'task'], msg: 'Unavailable' }] } } });
    await act(async () => { await result.current.mutateArchive(action); });
    expect(result.current.actionError).toBe('task: Unavailable');
    expect(result.current.mutating).toBe(false);
    await act(async () => { await result.current.mutateArchive(action); });
    expect(api.post).toHaveBeenLastCalledWith(`/api/tasks/A/${action}`);
    expect(refreshTasks).toHaveBeenCalledWith({ quiet: true });
    expect(result.current.actionError).toBe('');
    expect(result.current.mutating).toBe(false);
  });

  it('does not refresh the next route when an old archive response arrives', async () => {
    const hook = await ready();
    const old = deferred();
    api.post.mockReturnValueOnce(old.promise);
    let pending;
    act(() => { pending = hook.result.current.mutateArchive('archive'); });
    api.get.mockResolvedValue({ data: { task_id: 'B', status: 'completed' } });
    hook.rerender({ taskId: 'B' });
    await waitFor(() => expect(hook.result.current.task?.task_id).toBe('B'));
    await act(async () => { old.resolve({}); await pending; });
    expect(hook.refreshTasks).not.toHaveBeenCalled();
    expect(hook.result.current.mutating).toBe(false);
  });

  it('ignores a pending load after unmount', async () => {
    const hook = await ready();
    const old = deferred();
    api.get.mockReturnValueOnce(old.promise);
    let pending;
    act(() => { pending = hook.result.current.loadTask(); });
    hook.unmount();
    await act(async () => { old.reject(new Error('unmounted')); await pending; });
    expect(hook.result.current.error).toBe('');
  });

  it('rejects saved action and refresh callbacks after leaving their route', async () => {
    const hook = await ready();
    const oldLoad = hook.result.current.loadTask;
    const oldArchive = hook.result.current.mutateArchive;
    api.get.mockResolvedValue({ data: { task_id: 'B', status: 'completed' } });
    hook.rerender({ taskId: 'B' });
    await waitFor(() => expect(hook.result.current.task?.task_id).toBe('B'));
    api.get.mockClear();
    await act(async () => { await oldLoad(); await oldArchive('archive'); });
    expect(api.get).not.toHaveBeenCalled();
    expect(api.post).not.toHaveBeenCalled();
  });
});
