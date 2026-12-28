import React, { useEffect, useRef, useState } from 'react';
import { ActionIcon, NativeSelect, Tooltip, Button, Group, Modal, Paper, Stack, Text, Textarea, Title } from '@mantine/core';
import { IconCopy, IconHelpCircle, IconRefresh } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { useLocalStorage } from '@mantine/hooks';
import { reviewLanguages, reviewPrompt } from './reviewPrompt';
import api from '../../utils/api';

function useReviewEndpoint() {
  const [endpoint, setEndpoint] = useState(undefined);

  useEffect(() => {
    const controller = new AbortController();
    api.get('/api/translation-review/endpoint', {
      signal: controller.signal, silent: true, timeout: 5000,
    }).then(({ data }) => {
      if (!controller.signal.aborted) {
        const url = data?.url;
        setEndpoint(typeof url === 'string' && /^http:\/\/127\.0\.0\.1:\d+\/api\/agent$/.test(url) ? url : null);
      }
    }).catch(() => {
      if (!controller.signal.aborted) setEndpoint(null);
    });
    return () => controller.abort();
  }, []);

  return endpoint;
}

function ReviewGuideContent({ projectId, projectName, onRefresh, busy }) {
  const { t, i18n } = useTranslation();
  const endpoint = useReviewEndpoint();
  const promptInput = useRef(null);
  const [copyStatus, setCopyStatus] = useState(null);
  const loadingEndpoint = endpoint === undefined;
  const [preference, setPreference] = useLocalStorage({
    key: 'remis.review.feedbackLanguage', defaultValue: 'auto', getInitialValueInEffect: false,
  });
  const { language, options, value } = reviewLanguages(i18n?.resolvedLanguage || i18n?.language, preference, t);
  const prompt = reviewPrompt({ projectId, projectName, endpoint, language });

  const copyPrompt = async () => {
    try {
      await navigator.clipboard.writeText(prompt);
      setCopyStatus('copied');
    } catch {
      promptInput.current?.focus();
      promptInput.current?.select();
      setCopyStatus('copy_failed');
    }
  };

  return (
    <Stack gap="sm">
      <Text size="sm">{t('translation_review.guide.start')}</Text>
      <Group justify="space-between" gap="xs" align="center">
        <Group gap={4}>
          <Text size="sm" fw={600}>{t('translation_review.guide.prompt_label')}</Text>
          <Tooltip label={t('translation_review.guide.summary')} multiline w="min(360px, 80vw)"
            events={{ hover: true, focus: true, touch: true }} withArrow>
            <ActionIcon variant="subtle" aria-label={t('translation_review.guide.help')} size="sm">
              <IconHelpCircle size={18} />
            </ActionIcon>
          </Tooltip>
        </Group>
        <Group gap="xs">
          <Text size="sm">{t('translation_review.guide.language')}</Text>
          <NativeSelect aria-label={t('translation_review.guide.language')} data={options} value={value}
            onChange={event => { setPreference(event.currentTarget.value); setCopyStatus(null); }} />
        </Group>
      </Group>
      <Textarea
        ref={promptInput}
        aria-label={t('translation_review.guide.prompt_label')}
        readOnly
        lang="en"
        spellCheck={false}
        styles={{ input: { height: 'clamp(180px, 43vh, 540px)', lineHeight: 1.55, padding: 14 } }}
        value={loadingEndpoint ? '' : prompt}
        placeholder={loadingEndpoint ? t('translation_review.guide.loading') : undefined}
      />
      <Group gap="xs">
        <Button color="teal" size="sm" leftSection={<IconCopy size={16} />}
          onClick={copyPrompt} loading={loadingEndpoint}>
          {t('translation_review.guide.copy')}
        </Button>
        {copyStatus && <Text size="sm" role="status">{t('translation_review.guide.' + copyStatus)}</Text>}
      </Group>
      <Text size="sm" c="dimmed">{t('translation_review.guide.finish')}</Text>
      <Button variant="default" size="sm" leftSection={<IconRefresh size={16} />}
        onClick={onRefresh} disabled={Boolean(busy)} style={{ alignSelf: 'start' }}>
        {t('translation_review.refresh')}
      </Button>
    </Stack>
  );
}

export default function ReviewGuide({ projectId, projectName, empty, onRefresh, busy }) {
  const { t } = useTranslation();
  const [opened, setOpened] = useState(false);
  const title = t('translation_review.guide.title');
  const refreshFromDialog = () => {
    setOpened(false);
    onRefresh();
  };
  const content = (
    <ReviewGuideContent key={projectId} projectId={projectId} projectName={projectName} onRefresh={empty ? onRefresh : refreshFromDialog} busy={busy} />
  );

  if (empty) {
    return (
      <Paper withBorder p={{ base: 'md', sm: 'xl' }}>
        <Stack gap="sm">
          <Title order={3} size="h4">{t('translation_review.guide.welcome')}</Title>
          {content}
        </Stack>
      </Paper>
    );
  }

  return (
    <>
      <Button size="sm" variant="light" leftSection={<IconHelpCircle size={17} />} onClick={() => setOpened(true)}>
        {title}
      </Button>
      <Modal opened={opened} onClose={() => setOpened(false)} title={title} size="min(920px, 94vw)" centered
        closeButtonProps={{ 'aria-label': t('translation_review.guide.close') }}>
        {opened && content}
      </Modal>
    </>
  );
}
