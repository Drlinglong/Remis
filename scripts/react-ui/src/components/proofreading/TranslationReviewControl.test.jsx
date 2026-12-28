import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MantineProvider } from '@mantine/core';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import en from '../../i18n/locales/en/translation.json';
import api from '../../utils/api';
import TranslationReviewControl from './TranslationReviewControl';

vi.mock('../../utils/api', () => ({ default: { get: vi.fn(), post: vi.fn() } }));
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key, options) => (
      key.split('.').reduce((value, part) => value?.[part], en) || options?.defaultValue || key
    ).replace(/\{\{(\w+)\}\}/g, (_, token) => String(options?.[token] ?? '')),
  }),
}));

const coverage = { total: 1, reviewed: 1, clean: 0, flagged: 1, stale: 0, remaining: 0, unpaired: 2 };
const finding = {
  id: 1, key: 'demo:0', occurrence: 1, source: 'English $VAR$', target: 'Disk translation $VAR$',
  reason: 'Evidence from scripts', context: 'Neighboring item', suggestion: 'Use the correct term',
  replacement: 'Suggested disk value $VAR$', reviewers: ['Tess', 'Chris'], category: 'translation',
  impact: 'high', status: 'pending', stale: false, eligible: true,
};
const openReview = (props = {}) => {
  render((
    <MantineProvider>
      <TranslationReviewControl
        projectId="project"
        fileId="file"
        filename="demo.yml"
        documentRevision="rev1"
        onReloadFile={vi.fn().mockResolvedValue(true)}
        {...props}
      />
    </MantineProvider>
  ));
  fireEvent.click(screen.getByRole('button', { name: 'Agent review' }));
};

describe('Agent review panel', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.get.mockResolvedValue({ data: { revision: 'rev1', plan_id: 'plan1', coverage, findings: [finding] } });
  });

  it('shows excluded coverage and evidence while keeping the reviewer’s text out of the draft', async () => {
    openReview({ saveBlock: 'dirty' });
    expect(await screen.findByText('Entries excluded from coverage because they could not be paired with the source: 2.'))
      .toBeInTheDocument();
    const review = screen.getByRole('dialog');
    expect(within(review).getByText('Save your proofreading draft before applying review changes.')).toBeInTheDocument();
    expect(within(review).getByRole('button', { name: 'Accept and save all to file (1)' })).toBeDisabled();
    fireEvent.click(within(review).getByRole('button', { name: /demo:0/ }));
    await waitFor(() => expect(within(review).getByText('Disk translation $VAR$')).toBeVisible());
    expect(within(review).getByText('Evidence from scripts')).toBeVisible();
    expect(within(review).getByText('Reviewed by Tess · Chris')).toBeVisible();
    expect(within(review).getByRole('button', { name: 'Accept and save to file' })).toBeDisabled();
    expect(within(review).getByRole('button', { name: 'Dismiss' })).toBeEnabled();
    expect(api.post).not.toHaveBeenCalled();
  });

  it('shows a read-only document warning even when the source could not be paired', async () => {
    api.get.mockResolvedValueOnce({
      data: { revision: 'rev1', coverage, findings: [], write_blocked: 'source_fallback' },
    });
    openReview();
    expect(await screen.findByText('The matching source file could not be found.')).toBeInTheDocument();
    expect(screen.getByText('No findings for this file.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Accept and save all/ })).not.toBeInTheDocument();
  });
});
