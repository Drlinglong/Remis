import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { notifications } from '@mantine/notifications';
import api from '../utils/api';
import { normalizeGlossaryContentPayload } from '../utils/glossaryPayload';
import { useRequestScope } from './useRequestScope';

const EMPTY = { entries: [], totalCount: 0 };

export function useGlossaryContent({ viewMode, selectedFile, selectedGame, searchScope, filtering, pagination }) {
  const [content, setContent] = useState(EMPTY);
  const [isLoadingContent, setLoading] = useState(false);
  const { begin, invalidate } = useRequestScope();
  const owner = useRef(null);
  const { pageIndex, pageSize } = pagination;
  const { glossaryId, key: fileName, gameId } = selectedFile;

  const fetchGlossaryContent = useCallback(async () => {
    if (owner.current !== fetchGlossaryContent || viewMode !== 'editor') return;
    const current = begin('content');
    setLoading(true);
    try {
      let response;
      if (searchScope === 'file' && !filtering) {
        if (glossaryId) response = await api.get(
          `/api/glossary/content?glossary_id=${glossaryId}&page=${pageIndex + 1}&pageSize=${pageSize}`,
        );
      } else {
        const payload = {
          scope: searchScope,
          query: filtering,
          page: pageIndex + 1,
          pageSize,
          game_id: searchScope === 'game' ? (gameId || selectedGame) : null,
          file_name: searchScope === 'file' ? fileName : null,
        };
        if ((searchScope !== 'file' || payload.file_name) && (searchScope !== 'game' || payload.game_id)) {
          response = await api.post('/api/glossary/search', payload);
        }
      }
      if (current()) setContent(response ? normalizeGlossaryContentPayload(response.data) : EMPTY);
    } catch {
      if (!current()) return;
      notifications.show({ title: 'Error', message: 'Failed to load content.', color: 'red' });
      setContent(EMPTY);
    } finally {
      if (current()) setLoading(false);
    }
  }, [begin, fileName, filtering, gameId, glossaryId, pageIndex, pageSize, searchScope, selectedGame, viewMode]);

  useLayoutEffect(() => {
    owner.current = fetchGlossaryContent;
    setContent(EMPTY);
    setLoading(viewMode === 'editor');
    return () => { owner.current = null; invalidate(); };
  }, [fetchGlossaryContent, invalidate, viewMode]);

  useEffect(() => { fetchGlossaryContent(); }, [fetchGlossaryContent]);
  return {
    data: content.entries, rowCount: content.totalCount, isLoadingContent, fetchGlossaryContent,
    ownsContent: () => owner.current === fetchGlossaryContent,
  };
}
