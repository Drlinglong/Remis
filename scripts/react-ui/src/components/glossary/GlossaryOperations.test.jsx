import React from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { MantineProvider } from '@mantine/core';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import GlossaryOperations from './GlossaryOperations';

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key, options) => (
      typeof options === 'string' ? options : (options?.defaultValue || key)
    ),
    i18n: { language: 'en' },
  }),
}));

describe('GlossaryOperations editor entry', () => {
  it('opens AI inspection for the current glossary with explicit approval still required', async () => {
    render(
      <MantineProvider>
        <MemoryRouter>
          <GlossaryOperations
            selectedIds={[7]}
            glossaries={[{ glossary_id: 7, game_id: 'vic3', name: 'Core terminology' }]}
            targetLanguages={[{ code: 'en', name_local: 'English' }]}
            apiProviders={[{
              value: 'lm_studio',
              label: 'LM Studio',
              selected_model: 'local-model',
              available_models: ['local-model'],
            }]}
            operation={null}
            isMutating={false}
            onPreviewMerge={vi.fn()}
            onStartMerge={vi.fn()}
            onStartHealthCheck={vi.fn()}
            onLoadHealthHistory={vi.fn()}
            toolbarMode="health-only"
            defaultIncludeAiAdvice
          />
        </MemoryRouter>
      </MantineProvider>,
    );

    fireEvent.click(screen.getByRole('button', { name: 'AI inspection' }));

    expect(await screen.findByRole('checkbox', {
      name: 'Add advisory AI review after deterministic checks',
    })).toBeChecked();
    expect(screen.getByRole('checkbox', {
      name: 'I’m ready to send the flagged glossary entries to the selected provider for suggestions. The provider may charge. Suggestions are saved for review.',
    })).not.toBeChecked();
    expect(screen.getByRole('button', { name: 'Start health task' })).toBeDisabled();
    const approval = screen.getByRole('checkbox', { name: /send the flagged glossary entries/ });
    fireEvent.click(approval);
    expect(screen.getByRole('button', { name: 'Start health task' })).toBeEnabled();
  });

  it('requires a fresh merge preview after editing the destination during a request', async () => {
    let resolvePreview;
    const response = { unique_term_count: 1, duplicate_term_count: 0, conflict_count: 0, planned_term_count: 1, conflicts: [] };
    const preview = vi.fn()
      .mockImplementationOnce(() => new Promise((resolve) => { resolvePreview = resolve; }))
      .mockResolvedValue(response);
    const start = vi.fn().mockResolvedValue(true);
    render(
      <MantineProvider><MemoryRouter><GlossaryOperations
        selectedIds={[7, 8]}
        glossaries={[
          { glossary_id: 7, game_id: 'vic3', name: 'First' },
          { glossary_id: 8, game_id: 'vic3', name: 'Second' },
        ]}
        targetLanguages={[]}
        apiProviders={[]}
        onPreviewMerge={preview}
        onStartMerge={start}
      /></MemoryRouter></MantineProvider>,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Merge selected' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Preview merge' }));
    fireEvent.change(screen.getByRole('textbox', { name: 'Merged glossary name' }), { target: { value: 'New destination' } });
    await act(async () => { resolvePreview(response); });
    expect(screen.queryByRole('button', { name: 'Start merge task' })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Preview merge' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Start merge task' }));
    expect(start).toHaveBeenCalledWith([7, 8], expect.objectContaining({ target_name: 'New destination' }));
  });
});
