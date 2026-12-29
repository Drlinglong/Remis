import api from '../utils/api';

const projectReviewPath = projectId => `/api/translation-review/${encodeURIComponent(projectId)}`;

export const planPath = (projectId, fileId) => `${projectReviewPath(projectId)}/${encodeURIComponent(fileId)}`;

function compactView(data) {
  return data?.plan_id && Array.isArray(data.findings) ? data : null;
}

export async function readCompactReview(projectId, fileId, signal) {
  try {
    const { data } = await api.get(planPath(projectId, fileId), {
      params: { compact: true }, signal, silent: true,
    });
    return compactView(data);
  } catch {
    return null;
  }
}

export async function readReviewOverview(projectId, fileIds, signal) {
  try {
    const { data } = await api.post(projectReviewPath(projectId) + '/overview', {
      file_ids: fileIds,
    }, { signal, silent: true, timeout: 120_000 });

    const views = new Map();
    if (Array.isArray(data?.files)) {
      for (const item of data.files) {
        if (item && !item.error) views.set(item.file_id, compactView(item.view));
      }
    }
    return views;
  } catch (error) {
    const { status, data } = error.response ?? {};
    // An older API only matches GET at this path, or has no matching route.
    if (status === 405 || (status === 404 && data?.detail === 'Not Found')) return null;
    return new Map();
  }
}
