import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, Button, Group, Modal, Paper, ScrollArea, SimpleGrid, Stack, Text } from '@mantine/core';
import { IconChecklist, IconDeviceFloppy, IconRefresh } from '@tabler/icons-react';
import { useTranslationReview } from '../../hooks/useTranslationReview';
import TranslationReviewFindings from './TranslationReviewFindings';
import TranslationReviewHistory from './TranslationReviewHistory';

const coverageFields = ['reviewed', 'clean', 'flagged', 'stale', 'remaining'];

const ReviewCoverage = ({ coverage }) => {
  const { t } = useTranslation();
  return (
    <Paper withBorder p="sm">
      <Text fw={600} size="sm">{t('translation_review.coverage.title', coverage)}</Text>
      <SimpleGrid cols={{ base: 2, sm: 5 }} mt="xs" spacing="xs">
        {coverageFields.map(field => (
          <div key={field}>
            <Text size="xs" c="dimmed">{t('translation_review.coverage.' + field)}</Text>
            <Text size="sm" fw={600}>{coverage[field]}</Text>
          </div>
        ))}
      </SimpleGrid>
      {coverage.unpaired > 0 && (
        <Alert color="yellow" mt="sm">{t('translation_review.coverage.unpaired', { count: coverage.unpaired })}</Alert>
      )}
    </Paper>
  );
};

const ReviewFeedback = ({ feedback }) => {
  const { t } = useTranslation();
  if (!feedback) return null;
  return (
    <Alert color={feedback.code === 'saved' ? 'teal' : 'orange'}>
      <Text size="sm" role="status">
        {t('translation_review.feedback.' + feedback.code, { count: feedback.count })}
      </Text>
      {feedback.editorReloadFailed && (
        <Text size="sm">{t('translation_review.feedback.editor_reload_failed')}</Text>
      )}
      {feedback.refreshFailed && (
        <Text size="sm">{t('translation_review.feedback.refresh_failed')}</Text>
      )}
    </Alert>
  );
};

export default function TranslationReviewControl({
  projectId, fileId, filename, loading, saveBlock, documentRevision, onReloadFile,
}) {
  const { t } = useTranslation();
  const [opened, setOpened] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const { view, busy, feedback, refresh, decide, save, applicable, canApply, revisionMatches } =
    useTranslationReview({
      projectId, fileId, documentRevision, onReloadFile, mayApply: !saveBlock && !loading,
    });
  const block = saveBlock || (view && !revisionMatches && !loading ? 'revision' : null);
  const saveAll = () => save(applicable.map(finding => finding.id));
  return (
    <>
      <Button
        variant="outline"
        color="teal"
        mr="xs"
        size="sm"
        leftSection={<IconChecklist size={16} />}
        disabled={loading}
        onClick={() => { setOpened(true); refresh(); }}
      >
        {t('translation_review.title')}
      </Button>
      <Modal
        opened={opened}
        onClose={() => { if (busy !== 'apply') setOpened(false); }}
        withCloseButton={busy !== 'apply'}
        closeOnEscape={busy !== 'apply'}
        closeOnClickOutside={busy !== 'apply'}
        title={t('translation_review.title')}
        scrollAreaComponent={ScrollArea.Autosize}
        size="xl"
        centered
      >
        <Stack gap="sm">
          <Group justify="space-between" gap="xs">
            <Text size="sm" fw={600} style={{ overflowWrap: 'anywhere' }}>{filename}</Text>
            <Button
              size="xs"
              variant="subtle"
              leftSection={<IconRefresh size={14} />}
              loading={busy === 'load'}
              disabled={Boolean(busy)}
              onClick={refresh}
            >
              {t('translation_review.refresh')}
            </Button>
          </Group>
          <ReviewFeedback feedback={feedback} />
          {view && (
            <>
              <ReviewCoverage coverage={view.coverage} />
              {block && <Alert color="yellow">{t('translation_review.save_block.' + block)}</Alert>}
              {view.write_blocked && (
                <Alert color="yellow">
                  {t('translation_review.document_block.' + view.write_blocked, {
                    defaultValue: t('translation_review.blocked.document_blocked'),
                  })}
                </Alert>
              )}
              {applicable.length > 0 && (
                <Group>
                  <Button
                    size="sm"
                    leftSection={<IconDeviceFloppy size={16} />}
                    disabled={!canApply || Boolean(busy)}
                    onClick={saveAll}
                  >
                    {t('translation_review.save_all', { count: applicable.length })}
                  </Button>
                </Group>
              )}
              {view.findings.length ? (
                <TranslationReviewFindings
                  findings={view.findings}
                  busy={busy}
                  canApply={canApply}
                  onDecide={decide}
                  onSave={save}
                />
              ) : (
                <Text size="sm" c="dimmed">{t('translation_review.empty')}</Text>
              )}
            </>
          )}
          {view && (
            <Button
              size="xs"
              variant="subtle"
              aria-expanded={showHistory}
              style={{ alignSelf: 'flex-start' }}
              onClick={() => setShowHistory(open => !open)}
            >
              {t('translation_review.history.title')}
            </Button>
          )}
          {view && showHistory && (
            <TranslationReviewHistory key={view.plan_id} projectId={projectId} fileId={fileId} />
          )}
          {busy === 'apply' && <Text role="status" size="sm">{t('translation_review.saving')}</Text>}
        </Stack>
      </Modal>
    </>
  );
}
