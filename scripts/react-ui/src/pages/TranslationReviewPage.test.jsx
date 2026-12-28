import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MantineProvider } from '@mantine/core';
import { MemoryRouter } from 'react-router';
import { beforeEach, expect, it, vi } from 'vitest';
import api from '../utils/api';
import zh from '../i18n/locales/zh/translation.json';
import { getNavigationSections } from '../config/pageRegistry';
import TranslationReviewPage from './TranslationReviewPage';

vi.mock('../utils/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key, opts) => (key.split('.').reduce((v, k) => v?.[k], zh) || key)
      .replace(/\{\{(\w+)\}\}/g, (_, k) => String(opts?.[k] ?? '')),
  }),
}));

const finding = (id, target, eligible) => ({
  id, key: 'event.' + id, source: 'Original', target, replacement: target + '。', occurrence: 1,
  status: 'pending', category: 'translation', impact: 'medium', reason: '末尾缺少句号', eligible,
});
const view = id => ({
  plan_id: 'plan-' + id, coverage: { total: 2, reviewed: 2 },
  findings: [finding(1, id + ' 的译文', true), finding(2, id + ' 存疑', false)],
});
beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
  api.get.mockImplementation(async path => {
    if (path.startsWith('/api/projects?')) return { data: [{ project_id: 'p', name: '演示' }] };
    if (path.endsWith('/files')) return { data: ['甲', '乙'].map(id => ({
      file_type: 'translation', file_id: id, file_path: id + '.yml',
    })) };
    return { data: view(decodeURIComponent(path.split('/').pop())) };
  });
  api.post.mockResolvedValue({ data: { verified: true, applied: [1] } });
  render(<MantineProvider><MemoryRouter><TranslationReviewPage /></MemoryRouter></MantineProvider>);
});

it('places the dedicated page first and offers only the eligible selection', async () => {
  const quality = getNavigationSections({}).find(section => section.id === 'quality');
  expect(quality.pages[0].id).toBe('translation-review');
  expect(await screen.findByRole('button', { name: /一键采纳并保存（2 条）/ })).toBeEnabled();
  expect(api.post).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: '下一条' }));
  expect(screen.getByRole('link', { name: /在校对台打开/ })).toHaveAttribute('href', expect.stringContaining('fileId=%E4%B9%99'));
  fireEvent.change(screen.getByPlaceholderText(zh.translation_review.search), { target: { value: '甲' } });
  fireEvent.click(screen.getByRole('button', { name: /一键采纳并保存（1 条）/ }));
  await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
  expect(api.post).toHaveBeenCalledWith('/api/translation-review/p/%E7%94%B2/apply',
    { ids: [1], approved: true, plan_id: 'plan-甲' }, expect.anything());
  expect(await screen.findByText(/已写入磁盘并核验/)).toBeVisible();
});

it('never applies manual-only results and shows inline differences without writes', async () => {
  fireEvent.click(await screen.findByRole('button', { name: /显示差异/ }));
  expect(document.querySelector('ins')).toHaveTextContent('。');
  fireEvent.click(screen.getByRole('button', { name: /需人工判断 2/ }));
  expect(screen.getByRole('button', { name: /一键采纳并保存/ })).toBeDisabled();
  expect(api.post).not.toHaveBeenCalled();
});
