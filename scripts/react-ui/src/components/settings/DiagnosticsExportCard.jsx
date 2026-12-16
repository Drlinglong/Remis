import { Alert, Button, Card, Checkbox, Fieldset, Group, Modal, NativeSelect, Stack, Text } from '@mantine/core';
import { IconArchive } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import { DIAGNOSTICS_CATEGORIES, PAYLOAD_DEPENDENCIES, useDiagnosticsExport } from '../../hooks/useDiagnosticsExport';

function DiagnosticsExportModal({ controls, t, language }) {
  const { session, close, selectTask, toggleCategory, exportZip } = controls;
  if (!session) return null;
  const { tasks, taskId, categories, loading, exporting, taskListFailed, result } = session;
  const canIncludePayloads = PAYLOAD_DEPENDENCIES.every((category) => categories.includes(category));
  const dateFormat = new Intl.DateTimeFormat(language, { dateStyle: 'medium', timeStyle: 'short' });

  return (
    <Modal
      opened
      centered
      title={t('diagnostics_export.title')}
      onClose={close}
      withCloseButton={!exporting}
      closeOnEscape={!exporting}
      closeOnClickOutside={!exporting}
    >
      <Stack gap="md">
        <Text size="sm">{t('diagnostics_export.privacy')}</Text>
        {loading && <Text size="sm" aria-live="polite">{t('diagnostics_export.loading_tasks')}</Text>}
        {!loading && (
          <>
            {tasks.length > 0 ? (
              <NativeSelect
                label={t('diagnostics_export.task')}
                value={taskId}
                data={tasks.map(({ id, started_at: startedAt, status }) => ({
                  value: id,
                  label: [
                    Number.isFinite(Date.parse(startedAt)) ? dateFormat.format(new Date(startedAt)) : startedAt,
                    t(`task_center.status.${status}`, { defaultValue: status }),
                    id.slice(0, 8),
                  ].filter(Boolean).join(' · '),
                }))}
                disabled={exporting}
                onChange={(event) => selectTask(event.currentTarget.value)}
              />
            ) : (
              <Text size="sm" c="dimmed">
                {t(taskListFailed ? 'diagnostics_export.tasks_failed' : 'diagnostics_export.no_tasks')}
              </Text>
            )}
            <Fieldset legend={t('diagnostics_export.categories')} disabled={exporting}>
              <Stack gap="sm">
                {DIAGNOSTICS_CATEGORIES.map((category) => (
                  <Checkbox
                    key={category}
                    label={t(`diagnostics_export.items.${category}.label`)}
                    description={t(`diagnostics_export.items.${category}.description`)}
                    checked={categories.includes(category)}
                    disabled={(!taskId && category !== 'environment') || (category === 'payloads' && !canIncludePayloads)}
                    onChange={(event) => toggleCategory(category, event.currentTarget.checked)}
                  />
                ))}
              </Stack>
            </Fieldset>
          </>
        )}
        {result && (
          <Alert color={['saved', 'download_started'].includes(result) ? 'green' : 'red'} role="status">
            {t(`diagnostics_export.${result}`)}
          </Alert>
        )}
        <Group justify="flex-end">
          <Button variant="default" disabled={exporting} onClick={close}>{t('cancel')}</Button>
          <Button disabled={loading || !categories.length} loading={exporting} onClick={exportZip}>
            {t('diagnostics_export.save')}
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}

export default function DiagnosticsExportCard() {
  const { t, i18n } = useTranslation();
  const controls = useDiagnosticsExport();
  return (
    <>
      <Card withBorder p="lg" radius="md">
        <Group justify="space-between" align="flex-start">
          <div>
            <Text fw={600}>{t('diagnostics_export.title')}</Text>
            <Text size="sm" c="dimmed" maw={720}>{t('diagnostics_export.description')}</Text>
          </div>
          <Button variant="default" leftSection={<IconArchive size={16} />} onClick={controls.open}>
            {t('diagnostics_export.open')}
          </Button>
        </Group>
      </Card>
      <DiagnosticsExportModal controls={controls} t={t} language={i18n.language} />
    </>
  );
}
