import { fireEvent, render, screen } from '@testing-library/react';
import { MantineProvider } from '@mantine/core';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import en from '../../i18n/locales/en/translation.json';
import zh from '../../i18n/locales/zh/translation.json';
import ReviewComparison from './ReviewComparison';

const { locale } = vi.hoisted(() => ({ locale: { current: 'en' } }));

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key, options) => key.split('.').reduce((value, part) => value?.[part], locale.current === 'zh' ? zh : en)
      .replace(/\{\{(\w+)\}\}/g, (_, token) => String(options?.[token] ?? '')),
  }),
}));

function renderComparison(finding, language = 'en') {
  locale.current = language;
  const phrases = (language === 'zh' ? zh : en).translation_review;
  const view = render(<MantineProvider><ReviewComparison finding={finding} /></MantineProvider>);
  return {
    unmount: view.unmount,
    region: (field) => screen.getByRole('region', { name: phrases.field[field] }),
    button: (key = 'show_diff') => screen.getByRole('button', { name: phrases[key] }),
  };
}

function edits(region, tag) {
  return [...region.querySelectorAll(tag)].map(element => element.textContent);
}

describe('ReviewComparison', () => {
  beforeEach(() => sessionStorage.clear());
  it('toggles exact word changes and preserves both translations and the original source', () => {
    const finding = {
      source: 'English description $FLEET$',
      target: 'The old fleet returns. It will wait here.',
      replacement: 'The nearby fleet returns. It will dock here.',
    };
    const { region, button } = renderComparison(finding);
    const before = region('target');
    const after = region('replacement');

    expect(edits(before, 'del')).toEqual([]);
    expect(edits(after, 'ins')).toEqual([]);
    expect(document.getElementById(button().getAttribute('aria-controls'))).toContainElement(before);
    fireEvent.click(button());

    expect(edits(before, 'del')).toEqual(['old', 'wait']);
    expect(edits(after, 'ins')).toEqual(['nearby', 'dock']);
    expect(before.lastElementChild.textContent).toBe(finding.target);
    expect(after.lastElementChild.textContent).toBe(finding.replacement);
    expect(region('source').lastElementChild.textContent).toBe(finding.source);
    expect(region('source').querySelector('ins, del')).toBeNull();

    fireEvent.click(button('hide_diff'));
    expect(edits(before, 'del')).toEqual([]);
    expect(edits(after, 'ins')).toEqual([]);
    expect(button()).toBeVisible();
  });

  it('keeps the visual preference when the reviewer opens a different entry', () => {
    const first = renderComparison({ target: 'Old text', replacement: 'New text' });
    fireEvent.click(first.button());
    first.unmount();

    const second = renderComparison({ target: 'Before edit', replacement: 'After edit' });
    expect(second.button('hide_diff')).toBeVisible();
    expect(edits(second.region('replacement'), 'ins')).toEqual(['After']);
  });

  it('moves through aligned changes in both columns', () => {
    const { region, button } = renderComparison({
      target: 'A quiet port and a slow fleet.',
      replacement: 'A busy port and a fast fleet.',
    });
    fireEvent.click(button());
    expect(button('previous_change')).toBeDisabled();
    expect(region('target').querySelector('del[data-active]')?.textContent).toBe('quiet');
    expect(region('replacement').querySelector('ins[data-active]')?.textContent).toBe('busy');
    fireEvent.click(button('next_change'));
    expect(region('target').querySelector('del[data-active]')?.textContent).toBe('slow');
    expect(region('replacement').querySelector('ins[data-active]')?.textContent).toBe('fast');
    expect(button('next_change')).toBeDisabled();
    fireEvent.click(button('previous_change'));
    expect(region('replacement').querySelector('ins[data-active]')?.textContent).toBe('busy');
  });

  it('shows Chinese text and keeps Paradox expressions, escapes, and emoji intact', () => {
    const source = 'Original #bold $KEY|U$#!';
    const target = '旧港属于$COUNTRY|U$，\\n[GetState([SCOPE.GetRoot])] #bold 开放#! @gold!\n👩‍🔬';
    const replacement = '新港属于$NATION|U$，\\n[GetState([SCOPE.GetTarget])] #bold 开放#! @silver!\n👩‍🚀';
    const { region, button } = renderComparison({ source, target, replacement }, 'zh');

    fireEvent.click(button());
    expect(edits(region('target'), 'del')).toEqual([
      '旧', '$COUNTRY|U$', '[GetState([SCOPE.GetRoot])]', '@gold!', '👩‍🔬',
    ]);
    expect(edits(region('replacement'), 'ins')).toEqual([
      '新', '$NATION|U$', '[GetState([SCOPE.GetTarget])]', '@silver!', '👩‍🚀',
    ]);
    expect(region('target').lastElementChild.textContent).toBe(target);
    expect(region('replacement').lastElementChild.textContent).toBe(replacement);
    expect(region('source').lastElementChild.textContent).toBe(source);
  });

  it.each([undefined, null, '', ' \t', 'Existing translation'])(
    'keeps the current translation visible when there is no distinct replacement (%s)',
    (replacement) => {
      const { region } = renderComparison({ source: 'Original', target: 'Existing translation', replacement });
      expect(region('target')).toHaveTextContent('Existing translation');
      expect(screen.queryByRole('region', { name: en.translation_review.field.replacement })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: en.translation_review.show_diff })).not.toBeInTheDocument();
    },
  );

  it('can show an insertion for an empty current translation', () => {
    const { region, button } = renderComparison({ source: 'Original', target: '', replacement: 'New translation' });
    fireEvent.click(button());
    expect(edits(region('target'), 'del')).toEqual([]);
    expect(edits(region('replacement'), 'ins')).toEqual(['New translation']);
  });

  it('keeps distant unchanged text unmarked when the edit distance is small', () => {
    const middle = 'same words '.repeat(600);
    const { region, button } = renderComparison({
      target: 'Opening ' + middle + 'ending',
      replacement: 'Beginning ' + middle + 'closing',
    });
    fireEvent.click(button());
    expect(edits(region('target'), 'del')).toEqual(['Opening', 'ending']);
    expect(edits(region('replacement'), 'ins')).toEqual(['Beginning', 'closing']);
  });

  it('keeps the surrounding text when a large rewrite exceeds the precise alignment limit', () => {
    const current = 'before ' + 'old '.repeat(1200) + 'after';
    const suggested = 'before ' + 'new '.repeat(1200) + 'after';
    const { region, button } = renderComparison({ target: current, replacement: suggested });
    fireEvent.click(button());
    expect(edits(region('target'), 'del')).toEqual(['old '.repeat(1199) + 'old']);
    expect(edits(region('replacement'), 'ins')).toEqual(['new '.repeat(1199) + 'new']);
    expect(region('target').lastElementChild.textContent).toBe(current);
    expect(region('replacement').lastElementChild.textContent).toBe(suggested);
  });
});
