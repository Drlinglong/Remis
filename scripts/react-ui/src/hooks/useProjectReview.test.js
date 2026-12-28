import { act, renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from '../utils/api';
import { writeProofreadingSession } from './proofreadingSession';
import { useProjectReview } from './useProjectReview';

vi.mock('../utils/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));

const list = project => `/api/project/${project}/files`;
const path = (file, project = 'project') => `/api/translation-review/${project}/${file}`;
const file = (fileId, fields = {}) => ({
  file_id: fileId, file_path: 'C:\\Remis\\' + fileId + '.yml', file_type: 'translation', ...fields,
});
const finding = (id, fields = {}) => ({
  id, eligible: true, stale: false, status: 'pending', replacement: 'Revised', ...fields,
});
const plan = (fileId, findings, fields = {}) => ({
  plan_id: fileId + '-plan', write_blocked: null, findings, coverage: { total: 10 }, ...fields,
});
const firstPlan = plan('first', [
  finding(1),
  finding(2, { status: 'accepted' }),
  finding(3, { status: 'dismissed' }),
  finding(4, { replacement: null }),
  finding(5, { eligible: false }),
  finding(6, { stale: true }),
]);
const secondPlan = plan('second', [finding(7)]);
const thirdPlan = plan('third', [finding(8)]);
const failure = detail => ({ response: { status: 409, data: { detail } } });

const deferred = () => {
  let resolve;
  const promise = new Promise(settle => { resolve = settle; });
  return { promise, resolve };
};

const ready = async (projectId = 'project') => {
  const hook = renderHook(({ id }) => useProjectReview(id), { initialProps: { id: projectId } });
  await waitFor(() => expect(hook.result.current.busy).toBe(null));
  return hook;
};

describe('useProjectReview', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    sessionStorage.clear();
    api.get.mockImplementation(async (url) => {
      if (url === list('project')) return { data: [file('first'), file('second'), file('source', { file_type: 'source' })] };
      if (url === path('first')) return { data: firstPlan };
      if (url === path('second')) return { data: secondPlan };
      throw new Error('Unexpected GET ' + url);
    });
  });

  it('loads compact plans for translation files and isolates per-file load failures', async () => {
    api.get.mockImplementationOnce(async () => ({
      data: [file('first'), file('second'), file('unavailable'), file('source', { file_type: 'source' })],
    }));
    const { result } = await ready();
    expect(result.current.files.map(({ fileId, filename, applicable, error }) => ({
      fileId, filename, ids: applicable.map(item => item.id), error,
    }))).toEqual([
      { fileId: 'first', filename: 'first.yml', ids: [1, 2], error: null },
      { fileId: 'second', filename: 'second.yml', ids: [7], error: null },
      { fileId: 'unavailable', filename: 'unavailable.yml', ids: [], error: 'load_failed' },
    ]);
    expect(api.get).toHaveBeenCalledWith(path('first'), expect.objectContaining({ params: { compact: true } }));
    expect(result.current.progress).toEqual({ done: 3, total: 3 });
    expect(api.get.mock.calls.map(([url]) => url)).not.toContain(path('source'));
  });

  it('applies only eligible selections, checks drafts at the write boundary, and reports partial success', async () => {
    const { result } = await ready();
    const firstSave = deferred();
    api.post.mockReturnValueOnce(firstSave.promise);
    let applying;
    act(() => { applying = result.current.saveAll(); });
    expect(result.current.busy).toBe('apply');
    expect(result.current.progress).toEqual({ done: 0, total: 2 });
    expect(api.post).toHaveBeenCalledWith(path('first') + '/apply', {
      ids: [1, 2], plan_id: 'first-plan', approved: true,
    }, { silent: true });

    expect(writeProofreadingSession({
      projectId: 'project', fileId: 'second', patches: [{ value: 'Uncommitted edit' }],
    })).toBe(true);
    await act(() => result.current.saveAll());
    await act(() => result.current.decide('second', 7, 'dismissed', 'reason'));
    await act(() => result.current.refresh());
    expect(api.get).toHaveBeenCalledTimes(3);
    await act(async () => {
      firstSave.resolve({ data: { verified: true, applied: [1, 2] } });
      await applying;
    });

    expect(api.post).toHaveBeenCalledOnce();
    expect(result.current.results).toEqual([
      { fileId: 'first', code: 'saved', count: 2 },
      { fileId: 'second', code: 'draft_blocked', count: 0 },
    ]);
    expect(result.current.progress).toEqual({ done: 2, total: 2 });
    expect(result.current.files[1].draftBlocked).toBe(true);
    expect(sessionStorage.length).toBe(1);
  });

  it('applies only the provided subset and makes one request per selected file', async () => {
    const { result } = await ready();
    api.post.mockResolvedValueOnce({ data: { verified: true, applied: [2] } });
    await act(() => result.current.saveAll([
      { fileId: 'first', ids: [2] },
      { fileId: 'first', ids: [2] },
    ]));
    expect(api.post).toHaveBeenCalledOnce();
    expect(api.post).toHaveBeenCalledWith(path('first') + '/apply', {
      ids: [2], plan_id: 'first-plan', approved: true,
    }, { silent: true });
  });

  it.each([
    ['plan_changed', 'conflict'],
    ['archive_failed', 'archive_failed'],
    ['verification_failed', 'unverified'],
    ['saved_receipt_failed', 'receipt_failed'],
  ])('reconciles %s and continues other files without retrying a save', async (detail, code) => {
    const { result } = await ready();
    api.post
      .mockRejectedValueOnce(failure(detail))
      .mockResolvedValueOnce({ data: { verified: true, applied: [7] } });
    await act(() => result.current.saveAll());
    expect(result.current.results).toEqual([
      { fileId: 'first', code, count: 0 },
      { fileId: 'second', code: 'saved', count: 1 },
    ]);
    expect(api.post).toHaveBeenCalledTimes(2);
    expect(api.get.mock.calls.filter(([url]) => url === path('first'))).toHaveLength(2);
  });

  it('uses the plan from the last decision and rejects selections that include ineligible IDs', async () => {
    const { result } = await ready();
    await act(() => result.current.save('first', [1, 3]));
    expect(api.post).not.toHaveBeenCalled();

    api.post.mockResolvedValueOnce({ data: plan('new', [finding(2)]) });
    await act(() => result.current.decide('first', 1, 'dismissed', ' too broad '));
    expect(api.post).toHaveBeenLastCalledWith(path('first') + '/decide', {
      id: 1, status: 'dismissed', reason: 'too broad', plan_id: 'first-plan',
    }, { silent: true });
    expect(result.current.files[0].applicable.map(item => item.id)).toEqual([2]);

    api.post.mockResolvedValueOnce({ data: { verified: true, applied: [] } });
    await act(() => result.current.save('first', [2]));
    expect(api.post).toHaveBeenLastCalledWith(path('first') + '/apply', {
      ids: [2], plan_id: 'new-plan', approved: true,
    }, { silent: true });
    expect(result.current.results).toEqual([{ fileId: 'first', code: 'unverified', count: 0 }]);
  });

  it('discards an old project response and stops the remaining writes after navigation', async () => {
    const { result, rerender } = await ready();
    api.get
      .mockResolvedValueOnce({ data: [file('third')] })
      .mockResolvedValueOnce({ data: thirdPlan });
    const oldSave = deferred();
    api.post.mockReturnValueOnce(oldSave.promise);
    let applying;
    act(() => { applying = result.current.saveAll(); });
    rerender({ id: 'other' });
    await waitFor(() => expect(result.current.files.map(item => item.fileId)).toEqual(['third']));
    await act(async () => {
      oldSave.resolve({ data: { verified: true, applied: [1, 2] } });
      await applying;
    });
    expect(result.current.results).toEqual([]);
    expect(result.current.progress).toEqual({ done: 1, total: 1 });
    expect(api.post).toHaveBeenCalledOnce();
    expect(api.get.mock.calls.map(([url]) => url)).toEqual([
      list('project'), path('first'), path('second'), list('other'), path('third', 'other'),
    ]);
  });

  it('discards an old load even when the request finishes after being aborted', async () => {
    const pending = deferred();
    api.get.mockReturnValueOnce(pending.promise).mockResolvedValueOnce({ data: [] });
    const { result, rerender } = renderHook(({ id }) => useProjectReview(id), {
      initialProps: { id: 'project' },
    });
    rerender({ id: 'other' });
    await waitFor(() => expect(result.current.busy).toBe(null));
    await act(async () => { pending.resolve({ data: [file('first')] }); });
    expect(result.current.files).toEqual([]);
    expect(api.get).toHaveBeenCalledTimes(2);
    expect(api.get.mock.calls[0][1].signal.aborted).toBe(true);
  });
});
