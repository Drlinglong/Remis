import ReviewComparison from './ReviewComparison';
import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  Accordion, Badge, Box, Button, Group, Paper, SimpleGrid, Stack, Text, Textarea,
} from '@mantine/core';
import { IconDeviceFloppy } from '@tabler/icons-react';
import { isApplicableReview } from '../../hooks/useTranslationReview';

const decisions = ['accepted', 'dismissed', 'deferred'];
const resolutionColors = { accepted: 'blue', applied: 'teal', deferred: 'yellow' };

const ReviewEvidence = ({ finding }) => {
  const { t } = useTranslation();
  const paragraphs = [
    ['reason', finding.reason],
    ['suggestion', finding.suggestion],
    ['context', finding.context],
    ['decision_reason', finding.decision_reason],
  ];
  return (
    <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="xs">
      {paragraphs.filter(([, value]) => value != null && value !== '').map(([field, value]) => (
        <Paper key={field} withBorder p="xs">
          <Text size="xs" fw={600} c="dimmed">{t('translation_review.field.' + field)}</Text>
          <Text size="sm" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{value}</Text>
        </Paper>
      ))}
    </SimpleGrid>
  );
};

const ReviewActions = ({ finding, busy, canApply, onDecide, onSave }) => {
  const { t } = useTranslation();
  const [reason, setReason] = useState(finding.decision_reason || '');
  const canDecide = finding.status !== 'applied' && !finding.stale;
  return (
    <Stack gap="xs">
      {canDecide && (
        <>
          <details open={Boolean(finding.decision_reason)}>
            <summary style={{ cursor: 'pointer', fontSize: '0.875rem' }}>{t('translation_review.reason_optional')}</summary>
            <Textarea
              size="xs"
              maxLength={8000}
              aria-label={t('translation_review.reason_optional')}
              value={reason}
              onChange={(event) => setReason(event.currentTarget.value)}
              disabled={Boolean(busy)}
            />
          </details>
          <Group gap="xs">
            {decisions.map(status => (
              <Button
                key={status}
                size="xs"
                variant={finding.status === status ? "light" : "default"}
                aria-pressed={finding.status === status}
                disabled={Boolean(busy)}
                onClick={() => onDecide(finding.id, status, reason)}
              >
                {t('translation_review.action.' + status)}
              </Button>
            ))}
          </Group>
        </>
      )}
      {isApplicableReview(finding) && (
        <Button
          size="xs"
          leftSection={<IconDeviceFloppy size={14} />}
          style={{ alignSelf: 'flex-start' }}
          onClick={() => onSave([finding.id])}
          disabled={!canApply || Boolean(busy)}
        >
          {t('translation_review.save_one')}
        </Button>
      )}
    </Stack>
  );
};

export default function TranslationReviewFindings({ findings, busy, canApply, onDecide, onSave }) {
  const { t } = useTranslation();
  return (
    <Accordion variant="separated" transitionDuration={0}>
      {findings.map(finding => (
        <Accordion.Item value={String(finding.id)} key={finding.id}>
          <Accordion.Control>
            <Group gap="xs">
              <Text size="sm" fw={600} ff="monospace" style={{ overflowWrap: 'anywhere' }}>
                {finding.key} · {t('translation_review.occurrence', { occurrence: finding.occurrence })}
              </Text>
              <Badge variant="light" color={resolutionColors[finding.status] || 'gray'}>
                {t('translation_review.status.' + finding.status)}
              </Badge>
              {finding.stale && <Badge variant="light" color="orange">{t('translation_review.stale')}</Badge>}
            </Group>
          </Accordion.Control>
          <Accordion.Panel>
            <FindingDetail finding={finding} busy={busy} canApply={canApply} onDecide={onDecide} onSave={onSave} />
          </Accordion.Panel>
        </Accordion.Item>
      ))}
    </Accordion>
  );
}

export function FindingDetail({ finding, busy, canApply, onDecide, onSave }) {
  const { t } = useTranslation();
  return (
    <Stack gap="sm">
      <Group gap="xs">
        <Badge variant="outline">{t('translation_review.category.' + finding.category)}</Badge>
        <Badge variant="outline" color="gray">{t('translation_review.impact.' + finding.impact)}</Badge>
        <Text size="sm" c="dimmed">
          {t('translation_review.reviewer', {
            reviewer: (finding.reviewers?.length ? finding.reviewers : [finding.reviewer]).join(' · '),
          })}
        </Text>
      </Group>
      <ReviewComparison finding={finding} />
      <ReviewEvidence finding={finding} />
      {finding.blocked_reason && finding.status !== 'applied' && (
        <Box>
          <Text size="sm" c="dimmed">
            {t('translation_review.blocked.' + finding.blocked_reason, {
              defaultValue: t('translation_review.blocked.other'),
            })}
          </Text>
        </Box>
      )}
      <ReviewActions
        key={finding.status + ':' + (finding.decision_reason || '')}
        finding={finding}
        busy={busy}
        canApply={canApply}
        onDecide={onDecide}
        onSave={onSave}
      />
    </Stack>
  );
}
