import { useCallback, useLayoutEffect, useRef, useState } from 'react';
import api from '../utils/api';
import { readProofreadingSession } from './proofreadingSession';
import { classifyReviewError, isApplicableReview } from './useTranslationReview';

const initialState = {
  files: [], busy: null, progress: { done: 0, total: 0 }, results: [],
};

const planPath = (projectId, fileId) => (
  `/api/translation-review/${encodeURIComponent(projectId)}/${encodeURIComponent(fileId)}`
);

const hasDraft = (projectId, fileId) => Boolean(
  readProofreadingSession(undefined, { projectId, fileId })?.patches?.length,
);

const currentFile = (projectId, file) => ({
  ...file,
  draftBlocked: hasDraft(projectId, file.fileId),
  applicable: file.view?.plan_id && !file.view.write_blocked
    ? file.view.findings.filter(isApplicableReview)
    : [],
});

const loadReview = async (scope, file) => {
  const { projectId, signal } = scope;
  try {
    const { data } = await api.get(planPath(projectId, file.fileId), {
      params: { compact: true }, signal, silent: true,
    });
    if (!data?.plan_id || !Array.isArray(data.findings)) throw new Error('Invalid review plan');
    return currentFile(projectId, { ...file, view: data, error: null });
  } catch {
    return currentFile(projectId, { ...file, view: null, error: 'load_failed' });
  }
};

const resultFor = (fileId, code, count = 0) => ({ fileId, code, count });

const loadProject = async (scope) => {
  scope.publish({ files: [] });
  let files;
  try {
    const { data } = await api.get(`/api/project/${encodeURIComponent(scope.projectId)}/files`, {
      signal: scope.signal, silent: true,
    });
    files = data.filter(file => file.file_type === 'translation').map(file => ({
      fileId: file.file_id,
      filename: file.file_path.split(/[\\/]/).pop() || file.file_id,
      view: null,
      error: null,
    }));
  } catch {
    scope.publish({ results: [resultFor(null, 'load_failed')] });
    return;
  }

  // Keep the number of simultaneous document parses small for large projects.
  const total = files.length;
  scope.publish({ progress: { done: 0, total } });
  const loaded = [];
  for (let index = 0; index < total && !scope.signal.aborted; index += 4) {
    const batch = await Promise.all(files.slice(index, index + 4).map(file => loadReview(scope, file)));
    loaded.push(...batch);
    scope.publish({ files: [...loaded], progress: { done: loaded.length, total } });
  }
};

const run = async (scope, busy, operation) => {
  if (!scope || scope.signal.aborted || scope.state.busy) return;
  scope.publish({ busy, results: [], progress: initialState.progress });
  try {
    await operation(scope);
  } finally {
    scope.publish({ busy: null });
  }
};

const updateFile = (scope, file) => scope.publish({
  files: scope.state.files.map(item => item.fileId === file.fileId ? file : item),
});

const decideFinding = async (scope, fileId, id, status, reason) => {
  const file = scope.state.files.find(item => item.fileId === fileId);
  const finding = file?.view?.findings.find(item => item.id === id);
  if (!finding || finding.stale || finding.status === 'applied') return;
  try {
    const { data } = await api.post(planPath(scope.projectId, fileId) + '/decide', {
      id, status, reason: reason.trim(), plan_id: file.view.plan_id,
    }, { silent: true });
    if (scope.signal.aborted) return;
    updateFile(scope, currentFile(scope.projectId, { ...file, view: data, error: null }));
  } catch (error) {
    if (scope.signal.aborted) return;
    scope.publish({ results: [resultFor(fileId, classifyReviewError(error, 'decision'))] });
    updateFile(scope, await loadReview(scope, file));
  }
};

const applyFile = async (scope, file, ids) => {
  const { projectId } = scope;
  const { fileId, view } = file;
  if (hasDraft(projectId, fileId)) {
    updateFile(scope, currentFile(projectId, file));
    return resultFor(fileId, 'draft_blocked');
  }
  let outcome;
  try {
    const { data } = await api.post(planPath(projectId, fileId) + '/apply', {
      ids, plan_id: view.plan_id, approved: true,
    }, { silent: true });
    const applied = new Set(Array.isArray(data?.applied) ? data.applied : []);
    const count = ids.filter(id => applied.has(id)).length;
    const verified = data?.verified === true && count === ids.length;
    outcome = resultFor(fileId, verified ? 'saved' : 'unverified', count);
  } catch (error) {
    outcome = resultFor(fileId, classifyReviewError(error, 'apply'));
  }

  // Reconcile with the server after any write attempt. An uncertain result may have persisted.
  if (!scope.signal.aborted) updateFile(scope, await loadReview(scope, file));
  return outcome;
};

const applyFiles = async (scope, selections) => {
  const total = selections.length;
  scope.publish({ progress: { done: 0, total } });
  const results = [];
  for (const { file, ids } of selections) {
    if (scope.signal.aborted) return;
    results.push(await applyFile(scope, file, ids));
    scope.publish({ results: [...results], progress: { done: results.length, total } });
  }
};

const selectFile = (scope, fileId, ids) => {
  const file = scope?.state.files.find(item => item.fileId === fileId);
  if (!file || !ids?.length) return [];
  const allowed = new Set(file.applicable.map(item => item.id));
  const uniqueIds = [...new Set(ids)];
  return uniqueIds.every(id => allowed.has(id)) ? [{ file, ids: uniqueIds }] : [];
};

const selectAll = (scope, selection) => {
  if (!scope) return [];
  if (selection === undefined) {
    return scope.state.files.flatMap(file => (
      file.applicable.length ? [{ file, ids: file.applicable.map(item => item.id) }] : []
    ));
  }

  // Filtering may supply several groups from a file. Use its plan only once.
  const idsByFile = new Map();
  for (const { fileId, ids } of selection) {
    const previous = idsByFile.get(fileId) || [];
    idsByFile.set(fileId, [...previous, ...ids]);
  }
  return [...idsByFile].flatMap(([fileId, ids]) => selectFile(scope, fileId, ids));
};

export const useProjectReview = (projectId) => {
  const scopeRef = useRef(null);
  const [snapshot, setSnapshot] = useState(null);

  useLayoutEffect(() => {
    if (!projectId) return;
    const controller = new AbortController();
    const scope = {
      projectId,
      signal: controller.signal,
      state: initialState,
      publish(patch) {
        if (controller.signal.aborted) return;
        scope.state = { ...scope.state, ...patch };
        setSnapshot({ projectId, state: scope.state });
      },
    };
    scopeRef.current = scope;
    void run(scope, 'load', loadProject);
    return () => {
      controller.abort();
      scopeRef.current = null;
    };
  }, [projectId]);

  const activeScope = useCallback(() => (
    scopeRef.current?.projectId === projectId ? scopeRef.current : null
  ), [projectId]);

  const refresh = useCallback(() => run(activeScope(), 'load', loadProject), [activeScope]);
  const decide = useCallback((fileId, id, status, reason = '') => (
    run(activeScope(), 'decision', scope => decideFinding(scope, fileId, id, status, reason))
  ), [activeScope]);

  const save = useCallback((fileId, ids) => {
    const scope = activeScope();
    const selections = selectFile(scope, fileId, ids);
    if (selections.length) return run(scope, 'apply', () => applyFiles(scope, selections));
  }, [activeScope]);

  const saveAll = useCallback((selection) => {
    const scope = activeScope();
    const selections = selectAll(scope, selection);
    if (selections.length) return run(scope, 'apply', () => applyFiles(scope, selections));
  }, [activeScope]);

  const state = snapshot?.projectId === projectId ? snapshot.state : initialState;
  return { ...state, refresh, decide, save, saveAll };
};
