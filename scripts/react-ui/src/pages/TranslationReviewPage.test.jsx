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
const postWrite = vi.fn();
beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
});

function renderPage(views = {}, readOverview) {
  api.get.mockImplementation(async path => {
    if (path.startsWith('/api/projects?')) return { data: [{ project_id: 'p', name: '演示' }] };
    if (path.endsWith('/files')) return { data: ['甲', '乙'].map(id => ({
      file_type: 'translation', file_id: id, file_path: id + '.yml',
    })) };
    const id = decodeURIComponent(path.split('/').pop());
    return { data: views[id] || view(id) };
  });
  postWrite.mockResolvedValue({ data: { verified: true, applied: [1] } });
  api.post.mockImplementation(async (path, body, options) => {
    if (!path.endsWith('/overview')) return postWrite(path, body, options);
    if (readOverview) return readOverview();
    return { data: { files: body.file_ids.map(id => ({ file_id: id, view: views[id] || view(id), error: null })) } };
  });
  render(<MantineProvider><MemoryRouter><TranslationReviewPage /></MemoryRouter></MantineProvider>);
}

it('places the dedicated page first and offers only the eligible selection', async () => {
  renderPage();
  const quality = getNavigationSections({}).find(section => section.id === 'quality');
  expect(quality.pages[0].id).toBe('translation-review');
  expect(await screen.findByRole('button', { name: /一键采纳并保存（2 条）/ })).toBeEnabled();
  expect(postWrite).not.toHaveBeenCalled();
  expect(screen.queryByText(/预审/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: '下一条' }));
  expect(screen.getByRole('link', { name: /在校对台打开/ })).toHaveAttribute('href', expect.stringContaining('fileId=%E4%B9%99'));
  fireEvent.change(screen.getByPlaceholderText(zh.translation_review.search), { target: { value: '甲' } });
  fireEvent.click(screen.getByRole('button', { name: /一键采纳并保存（1 条）/ }));
  await waitFor(() => expect(postWrite).toHaveBeenCalledTimes(1));
  expect(postWrite).toHaveBeenCalledWith('/api/translation-review/p/%E7%94%B2/apply',
    { ids: [1], approved: true, plan_id: 'plan-甲' }, expect.anything());
  expect(await screen.findByText(/已写入磁盘并核验/)).toBeVisible();
});

it('never applies manual-only results and shows inline differences without writes', async () => {
  renderPage();
  fireEvent.click(await screen.findByRole('button', { name: /显示差异/ }));
  expect(document.querySelector('ins')).toHaveTextContent('。');
  fireEvent.click(screen.getByRole('button', { name: /需人工判断 2/ }));
  expect(screen.getByRole('button', { name: /一键采纳并保存/ })).toBeDisabled();
  expect(postWrite).not.toHaveBeenCalled();
});

it('shows the pre-review only when every eligible suggestion for its file is selected', async () => {
  const first = view('甲');
  first.findings.push(finding(3, '甲 的另一条建议', true));
  renderPage({
    甲: { ...first, context_review: { changed: 2, related: 47, reviewer: 'Agent' } },
    乙: { ...view('乙'), context_review: { changed: 1, related: 0, reviewer: 'Agent' } },
  });

  expect(await screen.findByText('关联条目已预审（47 条）')).toBeVisible();
  expect(screen.getByRole('button', { name: '一键采纳并保存（3 条）' })).toBeEnabled();

  const search = screen.getByRole('textbox', { name: zh.translation_review.search });
  fireEvent.change(search, { target: { value: '甲 的译文' } });
  expect(screen.queryByText(/预审/)).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: '一键采纳并保存（1 条）' })).toBeEnabled();

  fireEvent.change(search, { target: { value: '乙' } });
  expect(screen.getByText('上下文已预审（无关联条目）')).toBeVisible();
  expect(postWrite).not.toHaveBeenCalled();
});

it('keeps project navigation available while loading and shows when the user cancels', async () => {
  renderPage({}, () => new Promise(() => {}));
  const cancel = await screen.findByRole('button', { name: zh.cancel });
  await waitFor(() => expect(api.post).toHaveBeenCalled());
  const signal = api.post.mock.calls[0][2].signal;
  expect(screen.getByRole('textbox', { name: zh.translation_review.project })).toBeEnabled();
  fireEvent.click(cancel);

  expect(signal.aborted).toBe(true);
  expect(screen.getByRole('status')).toHaveTextContent(zh.task_center.status.cancelled);
  expect(screen.getByRole('button', { name: zh.translation_review.refresh })).toBeEnabled();
  expect(postWrite).not.toHaveBeenCalled();
});
