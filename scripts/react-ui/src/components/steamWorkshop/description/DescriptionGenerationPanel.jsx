import React, { useEffect, useState } from 'react';
import {
  Alert,
  Button,
  Group,
  Modal,
  Paper,
  Stack,
  Text,
} from '@mantine/core';
import { IconSparkles } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';

import { DescriptionGenerationSettings } from './DescriptionGenerationSettings';
import { useDescriptionModelConfig } from './useDescriptionModelConfig';

export function DescriptionGenerationPanel({
  isGenerating,
  onGenerate,
  workshopItemId,
}) {
  const { t } = useTranslation();
  const [confirmedItemId, setConfirmedItemId] = useState(null);
  if (confirmedItemId && confirmedItemId !== workshopItemId) setConfirmedItemId(null);
  const [language, setLanguage] = useState('zh-CN');
  // Initialize once so language changes and unrelated renders never overwrite
  // a template the user has already edited.
  const [userTemplate, setUserTemplate] = useState(
    () => t('steam_workshop.generation_default_template'),
  );
  const {
    isLoading: isConfigLoading,
    languageOptions,
    loadConfig,
    loadError,
    model,
    modelOptions,
    missingApiKey,
    provider,
    providerOptions,
    setModel,
    setProvider,
  } = useDescriptionModelConfig();

  const selectedLanguage = languageOptions.find((item) => item.value === language) || null;
  const selectedProvider = providerOptions.find((item) => item.value === provider) || null;
  const hasLanguages = languageOptions.length > 0;

  useEffect(() => {
    if (languageOptions.length === 0) return;
    if (languageOptions.some((item) => item.value === language)) return;
    setLanguage(
      languageOptions.find((item) => item.value === 'zh-CN')?.value
      || languageOptions[0].value,
    );
  }, [language, languageOptions]);

  const closeModal = () => setConfirmedItemId(null);

  const handleGenerate = async () => {
    if (!confirmedItemId || confirmedItemId !== workshopItemId) return;
    const created = await onGenerate({
      approved: true,
      expected_workshop_item_id: confirmedItemId,
      language,
      model,
      provider,
      target_language_name: selectedLanguage?.label || '',
      user_template: userTemplate,
    });
    if (created) {
      closeModal();
    }
  };

  const canGenerate = Boolean(
    workshopItemId
    && provider
    && model
    && !missingApiKey
    && selectedLanguage
    && userTemplate.trim(),
  );
  const hasProviders = providerOptions.length > 0;
  const hasModels = modelOptions.length > 0;
  const canOpenGeneration = Boolean(
    workshopItemId
    && !isConfigLoading
    && !loadError
    && hasProviders
    && hasModels
    && !missingApiKey
    && selectedLanguage,
  );

  return (
    <Paper withBorder p="md" data-remis-surface="paper">
      <Group justify="space-between" align="flex-start">
        <div style={{ minWidth: 0 }}>
          <Text fw={700}>{t('steam_workshop.generate_candidate_title')}</Text>
          <Text c="dimmed" size="sm">
            {workshopItemId
              ? t('steam_workshop.generate_candidate_desc', { workshopId: workshopItemId })
              : t('steam_workshop.generate_candidate_requires_id')}
          </Text>
        </div>
        <Button
          variant="light"
          leftSection={<IconSparkles size={16} />}
          loading={isConfigLoading || isGenerating}
          disabled={!canOpenGeneration}
          onClick={() => setConfirmedItemId(workshopItemId)}
        >
          {t('steam_workshop.model_generate')}
        </Button>
      </Group>

      <DescriptionGenerationSettings
        hasLanguages={hasLanguages}
        hasModels={hasModels}
        hasProviders={hasProviders}
        isConfigLoading={isConfigLoading}
        language={language}
        languageOptions={languageOptions}
        loadError={loadError}
        loadConfig={loadConfig}
        missingApiKey={missingApiKey}
        model={model}
        modelOptions={modelOptions}
        onLanguageChange={(value) => setLanguage(value || '')}
        onModelChange={(value) => setModel(value || '')}
        onProviderChange={(value) => setProvider(value || '')}
        onTemplateChange={(event) => setUserTemplate(event.currentTarget.value)}
        provider={provider}
        providerOptions={providerOptions}
        selectedLanguage={selectedLanguage}
        userTemplate={userTemplate}
      />

      <Modal
        opened={Boolean(confirmedItemId && confirmedItemId === workshopItemId)}
        onClose={closeModal}
        data-remis-surface="elevated"
        title={t('steam_workshop.confirm_model_generation')}
        size="lg"
      >
        <Stack data-remis-surface="elevated">
          <Alert color="yellow" title={t('steam_workshop.model_call_summary')}>
            <Stack gap="xs">
              <Text size="sm"><strong>{t('steam_workshop.workshop_id_label')}</strong>{confirmedItemId}</Text>
              <Text size="sm"><strong>{t('steam_workshop.api_provider_label')}</strong>{selectedProvider?.label || provider || t('steam_workshop.not_selected')}</Text>
              <Text size="sm"><strong>{t('steam_workshop.model_label')}</strong>{model || t('steam_workshop.not_selected')}</Text>
              <Text size="sm"><strong>{t('steam_workshop.description_language_label')}</strong>{selectedLanguage?.label || t('steam_workshop.not_selected')}</Text>
              <Text size="sm" c="dimmed">
                {t('steam_workshop.model_call_notice')}
              </Text>
            </Stack>
          </Alert>
          <Group justify="flex-end">
            <Button variant="default" onClick={closeModal}>{t('steam_workshop.cancel')}</Button>
            <Button
              loading={isGenerating}
              disabled={isGenerating || !canGenerate}
              onClick={handleGenerate}
            >
              {t('steam_workshop.confirm_generate')}
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Paper>
  );
}
