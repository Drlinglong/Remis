import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import api from '../utils/api';
import { useTranslationReview } from './useTranslationReview';

vi.mock('../utils/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));

const path = '/api/translation-review/project/file';
const finding = (id, fields = {}) => ({
  id, replacement: 'Corrected', eligible: true, stale: false, status: 'pending', ...fields,
});
const snapshot = (fields = {}) => ({
  revision: 'rev1',
  plan_id: 'plan1',
  findings: [
    finding(1),
    finding(2, { status: 'accepted' }),
    finding(3, { eligible: false, blocked_reason: 'conflict' }),
    finding(4, { stale: true }),
    finding(5, { replacement: null }),
    finding(6, { status: 'dismissed' }),
  ],
  ...fields,
});
const prepare = (props = {}) => {
  const options = {
    projectId: 'project',
    fileId: 'file',
    documentRevision: 'rev1',
    mayApply: true,
    onReloadFile: vi.fn().mockResolvedValue(true),
    ...props,
  };
  return { ...renderHook(() => useTranslationReview(options)), options };
};

describe('translation review workflow', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.get.mockResolvedValue({ data: snapshot() });
  });

  it('loads on request and persists an individual decision without a file save', async () => {
    const { result, options } = prepare();
    expect(api.get).not.toHaveBeenCalled();
    await act(() => result.current.refresh());
    expect(api.get).toHaveBeenCalledWith(path, expect.objectContaining({ signal: expect.anything() }));
    api.post.mockResolvedValue({ data: snapshot({ plan_id: 'plan2' }) });
    await act(() => result.current.decide(3, 'deferred', ' check old version '));
    expect(api.post).toHaveBeenCalledWith(path + '/decide', {
      id: 3, status: 'deferred', reason: 'check old version', plan_id: 'plan1',
    }, { silent: true });
    expect(result.current.view.plan_id).toBe('plan2');
    expect(options.onReloadFile).not.toHaveBeenCalled();
  });

  it('saves only eligible IDs with the current plan and refreshes the file and review', async () => {
    const { result, options } = prepare();
    await act(() => result.current.refresh());
    const ids = result.current.applicable.map(item => item.id);
    expect(ids).toEqual([1, 2]);
    await act(() => result.current.save([1, 3]));
    expect(api.post).not.toHaveBeenCalled();
    api.post.mockResolvedValue({ data: { applied: ids, verified: true } });
    api.get.mockResolvedValue({ data: snapshot({ plan_id: 'plan2', revision: 'rev2' }) });
    await act(() => result.current.save(ids));
    expect(api.post).toHaveBeenCalledWith(path + '/apply', {
      ids, plan_id: 'plan1', approved: true,
    }, { silent: true });
    expect(options.onReloadFile).toHaveBeenCalledOnce();
    expect(result.current.view.plan_id).toBe('plan2');
    expect(result.current.feedback).toEqual({ code: 'saved', count: 2, editorReloadFailed: false });
  });

  it.each([{ mayApply: false }, { documentRevision: 'other' }])(
    'does not submit a save for a blocked document (%o)', async (props) => {
      const { result } = prepare(props);
      await act(() => result.current.refresh());
      await act(() => result.current.save([1]));
      expect(result.current.canApply).toBe(false);
      expect(api.post).not.toHaveBeenCalled();
    },
  );

  it.each([
    ['archive_failed', 'archive_failed', true],
    ['saved_receipt_failed', 'receipt_failed', true],
    ['verification_failed', 'unverified', true],
    ['plan_changed', 'conflict', false],
  ])('reports %s and reconciles the file only when a write may have happened', async (detail, code, reload) => {
    const { result, options } = prepare();
    await act(() => result.current.refresh());
    api.post.mockRejectedValue({ response: { status: 409, data: { detail } } });
    await act(() => result.current.save([1]));
    expect(result.current.feedback.code).toBe(code);
    expect(options.onReloadFile).toHaveBeenCalledTimes(Number(reload));
    if (!reload) expect(result.current.view).toBe(null);
  });

  it('never reloads a different editor after the reviewed document is left', async () => {
    const { result, options, unmount } = prepare();
    await act(() => result.current.refresh());
    let resolveSave;
    api.post.mockImplementationOnce(() => new Promise(resolve => { resolveSave = resolve; }));
    let saving;
    act(() => { saving = result.current.save([1]); });
    unmount();
    await act(async () => {
      resolveSave({ data: { applied: [1], verified: true } });
      await saving;
    });
    expect(options.onReloadFile).not.toHaveBeenCalled();
    expect(api.get).toHaveBeenCalledOnce();
  });
});
