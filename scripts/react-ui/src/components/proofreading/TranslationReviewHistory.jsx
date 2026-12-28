import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, Loader, Paper, Stack, Text } from '@mantine/core';
import api from '../../utils/api';

export default function TranslationReviewHistory({ projectId, fileId }) {
  const { t, i18n } = useTranslation();
  const [result, setResult] = useState(null);

  useEffect(() => {
    const request = new AbortController();
    const path = '/api/translation-review/' + encodeURIComponent(projectId) + '/'
      + encodeURIComponent(fileId) + '/history';
    api.get(path, { signal: request.signal, silent: true })
      .then(({ data }) => { if (!request.signal.aborted) setResult(data.history); })
      .catch(() => { if (!request.signal.aborted) setResult(false); });
    return () => request.abort();
  }, [projectId, fileId]);

  if (result === null) return <Loader size="xs" aria-label={t('translation_review.history.title')} />;
  if (result === false) return <Alert color="orange">{t('translation_review.history.failed')}</Alert>;
  if (!result.length) return <Text size="sm" c="dimmed">{t('translation_review.history.empty')}</Text>;
  const formatter = new Intl.DateTimeFormat(i18n?.resolvedLanguage, {
    dateStyle: 'medium', timeStyle: 'short',
  });
  return (
    <Stack gap="xs">
      {result.map(decision => (
        <Paper key={decision.id} withBorder p="xs">
          <Text size="sm" ff="monospace">
            {decision.key} · {t('translation_review.occurrence', { occurrence: decision.occurrence })}
          </Text>
          <Text size="sm">
            {t('translation_review.status.' + decision.status)}
            {' · '}{decision.actor}
            {' · '}<time dateTime={decision.decided_at}>{formatter.format(new Date(decision.decided_at))}</time>
          </Text>
          {decision.reason && <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>{decision.reason}</Text>}
        </Paper>
      ))}
    </Stack>
  );
}
