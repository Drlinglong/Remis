import { useEffect, useRef, useState } from 'react';
import api from '../utils/api';

export const isApplicableReview = (finding) => (
  finding.eligible === true
  && !finding.stale
  && typeof finding.replacement === 'string'
  && (finding.status === 'pending' || finding.status === 'accepted')
);

export const classifyReviewError = (error, action) => {
  const { status, data } = error.response || {};
  const code = typeof data?.detail === 'string' ? data.detail : data?.detail?.code;
  if (code === 'archive_failed') {
    return 'archive_failed';
  }
  if (code === 'verification_failed') return 'unverified';
  if (code === 'saved_receipt_failed') return 'receipt_failed';
  if (status === 409) return 'conflict';
  return action === 'apply' && (!status || status >= 500) ? 'save_unknown' : action + '_failed';
};

// One instance per project/file. Replacing the instance on navigation invalidates its responses.
export const useTranslationReview = ({ projectId, fileId, onReloadFile, mayApply, documentRevision }) => {
  const path = '/api/translation-review/' + encodeURIComponent(projectId) + '/' + encodeURIComponent(fileId);
  const alive = useRef(false);
  const inFlight = useRef(false);
  const currentRead = useRef(null);
  const [view, setView] = useState(null);
  const [busy, setBusy] = useState(null);
  const [feedback, setFeedback] = useState(null);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      currentRead.current?.abort();
    };
  }, []);

  const run = async (action, operation) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(action);
    setFeedback(null);
    try {
      await operation();
    } catch (error) {
      if (alive.current) {
        const code = classifyReviewError(error, action);
        if (code === 'conflict' || action === 'apply') setView(null);
        setFeedback({ code });
      }
    } finally {
      inFlight.current = false;
      if (alive.current) setBusy(null);
    }
  };

  const getReview = async () => {
    const read = new AbortController();
    currentRead.current = read;
    try {
      const { data } = await api.get(path, { signal: read.signal, silent: true });
      if (alive.current) setView(data);
    } finally {
      if (currentRead.current === read) currentRead.current = null;
    }
  };

  const refresh = () => run('load', async () => {
    setView(null);
    await getReview();
  });

  const decide = (id, status, reason) => {
    if (!view?.plan_id) return;
    return run('decision', async () => {
      const { data } = await api.post(path + '/decide', {
        id, status, reason: reason.trim(), plan_id: view.plan_id,
      }, { silent: true });
      if (alive.current) setView(data);
    });
  };

  const revisionMatches = Boolean(documentRevision && view?.revision === documentRevision);
  const applicable = view?.findings.filter(isApplicableReview) || [];
  const canApply = mayApply && revisionMatches && !view?.write_blocked;

  const reloadAfterApply = async (code, count) => {
    if (!alive.current) return;
    setView(null);
    const reloaded = await onReloadFile();
    if (!alive.current) return;
    setFeedback({ code, count, editorReloadFailed: !reloaded });
    try {
      await getReview();
    } catch {
      if (alive.current) setFeedback({ code, count, editorReloadFailed: !reloaded, refreshFailed: true });
    }
  };

  const save = (ids) => {
    if (!canApply || !view?.plan_id || !ids.length) return;
    const allowed = new Set(applicable.map(finding => finding.id));
    if (ids.some(id => !allowed.has(id))) return;
    return run('apply', async () => {
      let data;
      try {
        ({ data } = await api.post(path + '/apply', {
          ids, plan_id: view.plan_id, approved: true,
        }, { silent: true }));
      } catch (error) {
        const code = classifyReviewError(error, 'apply');
        if (!['archive_failed', 'receipt_failed', 'save_unknown', 'unverified'].includes(code)) throw error;
        await reloadAfterApply(code);
        return;
      }
      const applied = new Set(Array.isArray(data?.applied) ? data.applied : []);
      const verified = data?.verified === true && ids.every(id => applied.has(id));
      await reloadAfterApply(verified ? 'saved' : 'unverified', applied.size);
    });
  };

  return { view, busy, feedback, refresh, decide, save, applicable, canApply, revisionMatches };
};
