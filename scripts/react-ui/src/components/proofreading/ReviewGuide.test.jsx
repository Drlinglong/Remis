import { MantineProvider } from '@mantine/core';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import en from '../../i18n/locales/en/translation.json';
import zh from '../../i18n/locales/zh/translation.json';
import api from '../../utils/api';
import ReviewGuide from './ReviewGuide';

let locale = en;
vi.mock('../../utils/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    i18n: { resolvedLanguage: locale === zh ? 'zh' : 'en' },
    t: (key, options) => key.split('.').reduce((value, part) => value[part], locale)
      .replace(/\{\{(\w+)\}\}/g, (_, token) => String(options?.[token] ?? '')),
  }),
}));

const endpoint = 'http://127.0.0.1:17382/api/agent';
const writeText = vi.fn();

function renderGuide(props = {}) {
  const onRefresh = vi.fn();
  render(
    <MantineProvider>
      <ReviewGuide projectId="anz" projectName="澳新风味包" onRefresh={onRefresh} {...props} />
    </MantineProvider>,
  );
  return onRefresh;
}

describe('External Agent review guide', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.resetAllMocks();
    locale = en;
    api.get.mockResolvedValue({ data: { url: endpoint } });
    writeText.mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } });
  });

  afterEach(() => {
    Reflect.deleteProperty(navigator, 'clipboard');
  });

  it('copies an English receipts-only prompt for the exact project and running backend', async () => {
    locale = zh;
    const guide = zh.translation_review.guide;
    const onRefresh = renderGuide({ empty: true });
    expect(screen.getByRole('heading', { name: guide.welcome })).toBeVisible();
    expect(screen.getByText(guide.start)).toBeVisible();
    const copy = screen.getByRole('button', { name: guide.copy });
    await waitFor(() => expect(copy).toBeEnabled());
    fireEvent.click(copy);

    expect(await screen.findByRole('status')).toHaveTextContent(guide.copied);
    const [prompt] = writeText.mock.calls[0];
    expect(prompt).toBe(screen.getByRole('textbox', { name: guide.prompt_label }).value);
    expect(prompt).toContain('{"project_id":"anz","name":"澳新风味包"}');
    expect(prompt).toContain(endpoint + '/translation-review/guide');
    expect(prompt).toContain('Record only entries actually reviewed');
    expect(prompt).toContain('Simplified Chinese (简体中文) [zh-CN]');
    expect(prompt).toContain('After /submit and before handing off');
    expect(prompt).toContain('POST /context-preview for that file with {plan_id, ids}');
    expect(prompt).toContain('POST /context-confirm for the same file');
    expect(prompt).toContain('{plan_id, ids, preview_id, reviewer, entries: [{key, occurrence, fingerprint}]}');
    expect(prompt).toContain('leave it unconfirmed and report the reason');
    expect(prompt).toContain('Do not change translations, call /apply, make paid requests');
    expect(api.get).toHaveBeenCalledWith('/api/translation-review/endpoint', expect.objectContaining({ silent: true }));
    expect(api.post).not.toHaveBeenCalled();
    expect(onRefresh).not.toHaveBeenCalled();
  });

  it('changes only feedback language, explains the prompt in the UI language and restores automatic mode', async () => {
    locale = zh;
    const guide = zh.translation_review.guide;
    renderGuide({ empty: true });
    const select = screen.getByRole('combobox', { name: guide.language });
    const prompt = screen.getByRole('textbox', { name: guide.prompt_label });
    await waitFor(() => expect(prompt.value).toContain(endpoint));
    expect(select.value).toBe('auto');
    fireEvent.change(select, { target: { value: 'ja' } });
    expect(prompt.value).toContain('Japanese (日本語) [ja]');
    expect(prompt.value).toContain('target language');
    fireEvent.focus(screen.getByRole('button', { name: guide.help }));
    await waitFor(() => expect(screen.getByText(guide.summary)).toBeVisible());
    fireEvent.click(screen.getByRole('button', { name: guide.copy }));
    expect(writeText).toHaveBeenCalledWith(prompt.value);
    await screen.findByRole('status');
    fireEvent.change(select, { target: { value: 'auto' } });
    expect(prompt.value).toContain('[zh-CN]');
    expect(screen.queryByRole('status')).toBeNull();
  });

  it('loads the endpoint only after opening the populated panel and closes it when refreshing', async () => {
    const guide = en.translation_review.guide;
    const onRefresh = renderGuide();
    expect(api.get).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: guide.title }));
    const dialog = await screen.findByRole('dialog', { name: guide.title });
    await waitFor(() => expect(within(dialog).getByRole('textbox').value).toContain(endpoint));
    fireEvent.click(within(dialog).getByRole('button', { name: en.translation_review.refresh }));
    expect(onRefresh).toHaveBeenCalledOnce();
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('leaves a selectable prompt for manual copying when clipboard access fails', async () => {
    const guide = en.translation_review.guide;
    writeText.mockRejectedValue(new Error('Clipboard permission denied'));
    renderGuide({ empty: true });
    const copy = screen.getByRole('button', { name: guide.copy });
    await waitFor(() => expect(copy).toBeEnabled());
    fireEvent.click(copy);

    expect(await screen.findByRole('status')).toHaveTextContent(guide.copy_failed);
    const prompt = screen.getByRole('textbox', { name: guide.prompt_label });
    expect(prompt).toHaveFocus();
    expect(prompt.selectionEnd - prompt.selectionStart).toBe(prompt.value.length);
  });

  it('asks the Agent to verify the local endpoint when the API returns an untrusted address', async () => {
    const guide = en.translation_review.guide;
    api.get.mockResolvedValue({ data: { url: 'http://unrelated.example/api/agent' } });
    renderGuide({ empty: true });
    const prompt = screen.getByRole('textbox', { name: guide.prompt_label });
    await waitFor(() => expect(prompt.value).toContain('Verify the local Remis Agent API address'));
    expect(prompt.value).not.toContain('unrelated.example');
    expect(prompt.value).not.toContain('1453');
  });
});
