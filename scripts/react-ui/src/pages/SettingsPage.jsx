import React, { useContext, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { Select, Group, Title, Text, Container, Paper, Stack, Divider, Tabs, Box, Button, Modal, Code } from '@mantine/core';
import api from '../utils/api';
import { IconLanguage, IconPalette, IconSettings, IconKey, IconMessage, IconInfoCircle, IconRobot } from '@tabler/icons-react';
import ThemeContext from '../ThemeContext';
import { AVAILABLE_THEMES } from '../config/themes';
import ApiSettingsTab from '../components/ApiSettingsTab';
import PromptSettingsTab from '../components/PromptSettingsTab';
import VersionInfoTab from '../components/VersionInfoTab';
import ReferenceLibraryMaintenanceCard from '../components/settings/ReferenceLibraryMaintenanceCard';
import DiagnosticsExportCard from '../components/settings/DiagnosticsExportCard';
import CopilotSettingsTab from '../components/settings/CopilotSettingsTab';
import { FEATURES } from '../config/features';
import { useTutorial, getTutorialKey } from '../context/TutorialContextCore';
import {
    UnsavedChangesGuardProvider,
    useUnsavedChangesGuardContext,
} from '../hooks/useUnsavedChangesGuard';

import styles from './SettingsPage.module.css';


const SettingsPageContent = () => {
    const { t, i18n } = useTranslation();
    const { theme, toggleTheme } = useContext(ThemeContext);
    const { startTour, setPageContext } = useTutorial();
    const [resetProjectDbModalOpen, setResetProjectDbModalOpen] = React.useState(false);
    const [resetDemoModalOpen, setResetDemoModalOpen] = React.useState(false);
    const [showTutorialPrompt, setShowTutorialPrompt] = React.useState(false);
    const [activeTab, setActiveTab] = React.useState('general');
    const [rpmLimit, setRpmLimit] = React.useState('40');
    const [databaseFile, setDatabaseFile] = React.useState('remis.sqlite');
    const { requestNavigation } = useUnsavedChangesGuardContext();

    useEffect(() => {
        const savedLanguage = localStorage.getItem('language');
        if (savedLanguage) {
            i18n.changeLanguage(savedLanguage);
        }

        const context = activeTab === 'api' ? 'settings-api' : 'settings';
        setPageContext(context);

        // Fetch current RPM limit
        const fetchRpm = async () => {
            try {
                const response = await api.get('/api/config');
                if (response.data && response.data.rpm_limit) {
                    setRpmLimit(response.data.rpm_limit.toString());
                }
            } catch (err) {
                console.error("Failed to fetch RPM limit:", err);
            }
        };
        fetchRpm();

        // Check for first-time user on this page
        const tutorialKey = getTutorialKey(`${context}_prompt_seen`);
        const hasSeenTutorialPrompt = localStorage.getItem(tutorialKey);
        if (!hasSeenTutorialPrompt) {
            setShowTutorialPrompt(true);
        }
    }, [i18n, setPageContext, activeTab]);

    const handleLanguageChange = (value) => {
        i18n.changeLanguage(value);
        localStorage.setItem('language', value);
    };

    const handleThemeChange = (value) => {
        toggleTheme(value);
    };

    const handleRpmChange = async (value) => {
        setRpmLimit(value);
        try {
            await api.post('/api/config/rpm', { rpm: parseInt(value) });
        } catch (err) {
            console.error("Failed to update RPM limit:", err);
        }
    };

    return (
        <Box style={{ flex: 1, overflowY: 'auto', height: '100%' }}>
            <Container fluid py="xl">
                <Paper data-remis-surface="surface" withBorder p="xl" radius="md" className={styles.glassCard}>
                    <Title order={2} mb="xl" className={styles.headerTitle}>{t('page_title_settings')}</Title>

                    <Tabs
                        value={activeTab}
                        onChange={(nextTab) => {
                            if (nextTab) requestNavigation(() => setActiveTab(nextTab));
                        }}
                    >
                        <Tabs.List mb="lg">
                            <Tabs.Tab id="settings-tab-general" value="general" leftSection={<IconSettings size={16} />}>
                                {t('settings_general') || 'General'}
                            </Tabs.Tab>
                            <Tabs.Tab id="settings-tab-api" value="api" leftSection={<IconKey size={16} />}>
                                {t('settings_api') || 'API Settings'}
                            </Tabs.Tab>
                            {FEATURES.ENABLE_REMIS_COPILOT && (
                                <Tabs.Tab id="settings-tab-copilot" value="copilot" leftSection={<IconRobot size={16} />}>
                                    小助手设置
                                </Tabs.Tab>
                            )}
                            <Tabs.Tab value="prompts" leftSection={<IconMessage size={16} />}>
                                {t('settings_prompts') || 'Prompt Settings'}
                            </Tabs.Tab>
                            <Tabs.Tab id="settings-tab-version" value="version" leftSection={<IconInfoCircle size={16} />}>
                                {t('version_info.tab_title') || 'Version Info'}
                            </Tabs.Tab>
                        </Tabs.List>

                        <Tabs.Panel value="general">
                            <Stack gap="lg">
                                <Group justify="space-between">
                                    <Group>
                                        <IconLanguage size={20} />
                                        <Text fw={500}>{t('settings_language')}</Text>
                                    </Group>
                                    <Select
                                        value={i18n.language}
                                        onChange={handleLanguageChange}
                                        data={[
                                            { value: 'en', label: 'English (en-US)' },
                                            { value: 'zh', label: '简体中文 (zh-CN)' },
                                            { value: 'ru', label: 'Русский (ru-RU)' },
                                            { value: 'fr', label: 'Français (fr-FR)' },
                                            { value: 'de', label: 'Deutsch (de-DE)' },
                                            { value: 'es', label: 'Español (es-ES)' },
                                            { value: 'ja', label: '日本語 (ja-JP)' },
                                            { value: 'ko', label: '한국어 (ko-KR)' },
                                            { value: 'pl', label: 'Polski (pl-PL)' },
                                            { value: 'pt-BR', label: 'Português (pt-BR)' },
                                            { value: 'tr', label: 'Türkçe (tr-TR)' },
                                        ]}
                                        style={{ width: 200 }}
                                    />
                                </Group>

                                <Divider />

                                <Group id="settings-theme-group" justify="space-between">
                                    <Group>
                                        <IconPalette size={20} />
                                        <Text fw={500}>{t('settings_theme')}</Text>
                                    </Group>
                                    <Select
                                        value={theme}
                                        onChange={handleThemeChange}
                                        data={AVAILABLE_THEMES.map(theme => ({ value: theme.id, label: t(theme.nameKey) }))}
                                        style={{ width: 200 }}
                                    />
                                </Group>

                                <Divider />

                                <Group justify="space-between">
                                    <Group>
                                        <IconSettings size={20} />
                                        <Box>
                                            <Text fw={500}>{t('settings_rpm_limit') || "Global RPM Limit"}</Text>
                                            <Text size="xs" c="dimmed">{t('settings_rpm_limit_desc') || "Requests Per Minute (Shared by all providers)"}</Text>
                                        </Box>
                                    </Group>
                                    <Select
                                        value={rpmLimit}
                                        onChange={handleRpmChange}
                                        data={[
                                            { value: '5', label: '5 RPM' },
                                            { value: '10', label: '10 RPM' },
                                            { value: '20', label: '20 RPM' },
                                            { value: '30', label: '30 RPM' },
                                            { value: '40', label: '40 RPM' },
                                            { value: '100', label: '100 RPM' },
                                            { value: '200', label: '200 RPM' },
                                        ]}
                                        style={{ width: 200 }}
                                    />
                                </Group>

                                <Divider my="xl" label={t('settings_system_maintenance')} labelPosition="center" />

                                <DiagnosticsExportCard />

                                <ReferenceLibraryMaintenanceCard t={t} />

                                <Group justify="space-between" align="flex-start">
                                    <Box>
                                        <Text fw={500} c="red">{t('settings_reset_db_title')}</Text>
                                        <Text size="sm" c="dimmed" maw={720}>
                                            {t('settings_reset_db_desc')}
                                        </Text>
                                        <Text size="sm" mt="xs">
                                            <Text component="span" fw={600}>{t('settings_database_file_label')}</Text>{' '}
                                            <Code>{databaseFile}</Code>
                                        </Text>
                                    </Box>
                                    <Group gap="xs" wrap="nowrap">
                                        <Button
                                            variant="default"
                                            onClick={async () => {
                                                try {
                                                    const response = await api.post('/api/system/open-database-folder');
                                                    if (response.data?.database_file) {
                                                        setDatabaseFile(response.data.database_file);
                                                    }
                                                } catch (e) {
                                                    const detail = e?.response?.data?.detail || e?.message || '';
                                                    alert(`${t('error_cannot_open_folder')}: ${detail}`);
                                                }
                                            }}
                                        >
                                            {t('button_open_folder')}
                                        </Button>
                                        <Button color="red" variant="light" onClick={() => setResetProjectDbModalOpen(true)}>
                                            {t('btn_reset_db')}
                                        </Button>
                                    </Group>
                                </Group>

                                <Divider />

                                <Group justify="space-between" align="flex-start">
                                    <Box>
                                        <Text fw={500} c="orange">{t('settings_reset_demo_title')}</Text>
                                        <Text size="sm" c="dimmed" maw={720}>
                                            {t('settings_reset_demo_desc')}
                                        </Text>
                                    </Box>
                                    <Button color="orange" variant="light" onClick={() => setResetDemoModalOpen(true)}>
                                        {t('btn_reset_demo')}
                                    </Button>
                                </Group>
                            </Stack>
                        </Tabs.Panel>

                        <Tabs.Panel value="api">
                            <ApiSettingsTab />
                        </Tabs.Panel>

                        {FEATURES.ENABLE_REMIS_COPILOT && (
                            <Tabs.Panel value="copilot">
                                <CopilotSettingsTab />
                            </Tabs.Panel>
                        )}

                        <Tabs.Panel value="prompts">
                            <PromptSettingsTab />
                        </Tabs.Panel>

                        <Tabs.Panel value="version">
                            <VersionInfoTab />
                        </Tabs.Panel>
                    </Tabs>
                </Paper>
            </Container>

            <Modal
                opened={resetProjectDbModalOpen}
                onClose={() => setResetProjectDbModalOpen(false)}
                title={<Text c="red" fw={700}>{t('modal_reset_db_title')}</Text>}
                centered
            >
                <Stack>
                    <Text size="sm">
                        {t('modal_reset_db_confirm_text')}
                    </Text>
                    <Text size="sm" fw={700}>
                        {t('modal_reset_db_impact_title')}
                    </Text>
                    <ul style={{ fontSize: '0.9em', marginTop: 0 }}>
                        <li>{t('modal_reset_db_impact_1')}</li>
                        <li>{t('modal_reset_db_impact_2')}</li>
                    </ul>
                    <Text size="sm" fw={700} c="green">
                        {t('modal_reset_db_safe_title')}
                    </Text>
                    <ul style={{ fontSize: '0.9em', marginTop: 0 }}>
                        <li>{t('modal_reset_db_safe_1')}</li>
                        <li>{t('modal_reset_db_safe_2')}</li>
                        <li>{t('modal_reset_db_safe_3')}</li>
                    </ul>

                    <Group justify="flex-end" mt="md">
                        <Button variant="default" onClick={() => setResetProjectDbModalOpen(false)}>{t('cancel')}</Button>
                        <Button color="red" onClick={async () => {
                            try {
                                await api.post('/api/system/reset-project-db');
                                setResetProjectDbModalOpen(false);
                                alert(t('msg_reset_success'));
                                window.location.reload();
                            } catch (e) {
                                const detail = e?.response?.data?.detail || e?.message || '';
                                alert(`${t('msg_reset_fail')}${detail}`);
                            }
                        }}>
                            {t('btn_confirm_reset')}
                        </Button>
                    </Group>
                </Stack>
            </Modal>

            <Modal
                opened={resetDemoModalOpen}
                onClose={() => setResetDemoModalOpen(false)}
                title={<Text c="orange" fw={700}>{t('modal_reset_demo_title')}</Text>}
                centered
            >
                <Stack>
                    <Text size="sm">{t('modal_reset_demo_confirm_text')}</Text>
                    <Text size="sm" fw={700}>{t('modal_reset_demo_impact_title')}</Text>
                    <ul style={{ fontSize: '0.9em', marginTop: 0 }}>
                        <li>{t('modal_reset_demo_impact_1')}</li>
                        <li>{t('modal_reset_demo_impact_2')}</li>
                    </ul>
                    <Text size="sm" fw={700} c="green">{t('modal_reset_demo_safe_title')}</Text>
                    <ul style={{ fontSize: '0.9em', marginTop: 0 }}>
                        <li>{t('modal_reset_demo_safe_1')}</li>
                        <li>{t('modal_reset_demo_safe_2')}</li>
                    </ul>

                    <Group justify="flex-end" mt="md">
                        <Button variant="default" onClick={() => setResetDemoModalOpen(false)}>{t('cancel')}</Button>
                        <Button color="orange" onClick={async () => {
                            try {
                                const response = await api.post('/api/system/reset-demo-state');
                                setResetDemoModalOpen(false);
                                const backup = response.data?.backup_root || '';
                                alert(`${t('msg_reset_demo_success')} ${backup}`.trim());
                                window.location.reload();
                            } catch (e) {
                                const detail = e?.response?.data?.detail || e?.message || '';
                                alert(`${t('msg_reset_demo_fail')}${detail}`);
                            }
                        }}>
                            {t('btn_confirm_reset')}
                        </Button>
                    </Group>
                </Stack>
            </Modal>

            <Modal
                opened={showTutorialPrompt}
                onClose={() => {
                    setShowTutorialPrompt(false);
                    const context = activeTab === 'api' ? 'settings-api' : 'settings';
                    localStorage.setItem(getTutorialKey(`${context}_prompt_seen`), 'true');
                }}
                title={t('tutorial.auto_start_prompt.title')}
                centered
                radius="md"
            >
                <Stack>
                    <Text size="sm">
                        {t('tutorial.auto_start_prompt.message')}
                    </Text>
                    <Group justify="flex-end" mt="md">
                        <Button variant="subtle" color="gray" onClick={() => {
                            setShowTutorialPrompt(false);
                            const context = activeTab === 'api' ? 'settings-api' : 'settings';
                            localStorage.setItem(getTutorialKey(`${context}_prompt_seen`), 'true');
                        }}>
                            {t('tutorial.auto_start_prompt.cancel')}
                        </Button>
                        <Button color="blue" onClick={() => {
                            setShowTutorialPrompt(false);
                            const context = activeTab === 'api' ? 'settings-api' : 'settings';
                            localStorage.setItem(getTutorialKey(`${context}_prompt_seen`), 'true');
                            startTour(context);
                        }}>
                            {t('tutorial.auto_start_prompt.confirm')}
                        </Button>
                    </Group>
                </Stack>
            </Modal>
        </Box >
    );
};

const SettingsPage = () => (
    <UnsavedChangesGuardProvider>
        <SettingsPageContent />
    </UnsavedChangesGuardProvider>
);

export default SettingsPage;
