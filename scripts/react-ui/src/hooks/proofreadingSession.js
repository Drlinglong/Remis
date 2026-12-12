import {
    applyProofreadingDraftPatches,
    getProofreadingDraftPatches,
} from '../components/proofreading/proofreadingEntryState';

export const PROOFREADING_SESSION_KEY = 'remis_proofreading_session_v1';

const documentKey = ({ projectId, fileId }) => JSON.stringify([projectId, fileId]);

const readSession = (storage) => {
    const parsed = JSON.parse(storage.getItem(PROOFREADING_SESSION_KEY));
    if (parsed?.version === 2) return parsed;
    const recent = parsed?.version === 1 ? parsed : null;
    return { version: 2, recent, drafts: recent?.patches?.length ? { [documentKey(recent)]: recent } : {} };
};

export const readProofreadingSession = (storage = sessionStorage, document = null) => {
    try {
        const { recent, drafts } = readSession(storage);
        if (!document) return recent;
        const key = documentKey(document);
        return drafts[key] ?? (recent && documentKey(recent) === key ? recent : null);
    } catch {
        return null;
    }
};

export const writeProofreadingSession = (snapshot, storage = sessionStorage) => {
    try {
        const session = readSession(storage);
        session.recent = { ...snapshot, updatedAt: Date.now() };
        const key = documentKey(snapshot);
        if (snapshot.patches?.length) session.drafts[key] = session.recent;
        else delete session.drafts[key];
        storage.setItem(PROOFREADING_SESSION_KEY, JSON.stringify(session));
        return true;
    } catch {
        return false;
    }
};

export const clearProofreadingSession = (storage = sessionStorage, document = null) => {
    try {
        if (!document) {
            storage.removeItem(PROOFREADING_SESSION_KEY);
            return;
        }
        const session = readSession(storage);
        const key = documentKey(document);
        delete session.drafts[key];
        if (session.recent && documentKey(session.recent) === key) session.recent = null;
        storage.setItem(PROOFREADING_SESSION_KEY, JSON.stringify(session));
    } catch {
        // Storage may be unavailable in hardened browser contexts.
    }
};

export const createProofreadingSessionSnapshot = ({
    fileInfo,
    documentRevision,
    rows,
    query = '',
    filter = 'all',
    focusedEntryKey = null,
    scrollOffset = 0,
    originTaskId = null,
}) => ({
    projectId: fileInfo?.project_id || null,
    fileId: fileInfo?.file_id || null,
    documentRevision: documentRevision || null,
    patches: getProofreadingDraftPatches(rows || []),
    query,
    filter,
    focusedEntryKey,
    scrollOffset: Number.isFinite(scrollOffset) ? scrollOffset : 0,
    originTaskId: originTaskId || null,
});

export const restoreProofreadingRows = ({ rows, documentRevision, snapshot }) => {
    if (!snapshot?.patches?.length) {
        return { rows, status: 'clean' };
    }
    if (!snapshot.documentRevision || snapshot.documentRevision !== documentRevision) {
        return { rows, status: 'conflict' };
    }
    return {
        rows: applyProofreadingDraftPatches(rows, snapshot.patches),
        status: 'restored',
    };
};
