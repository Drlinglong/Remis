import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import DocumentReader from './DocumentReader';

it('pages local entries, finds keys and preserves the exact script behind the sample', () => {
  const strings = new Map(Array.from({ length: 30 }, (_, i) => ['entry.' + i, '[COUNTRY.GetName]']));
  strings.set('VISIT_TITLE', '[COUNTRY.GetName]与[TARGET_COUNTRY.GetName]互访');
  const edit = vi.fn();
  const studio = { strings, language: 'simp_chinese', enabled: true, samples: { values: {}, edit } };
  const { rerender } = render(<DocumentReader studio={studio} zh />);
  expect(screen.getAllByRole('article')).toHaveLength(30);
  fireEvent.click(screen.getByText('下一页'));
  expect(screen.getByRole('article')).toHaveTextContent('英国与法国互访');
  fireEvent.click(screen.getByText('法国'));
  expect(edit).toHaveBeenCalledWith(expect.objectContaining({ raw: '[TARGET_COUNTRY.GetName]' }));
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'visit_' } });
  expect(screen.getByText('上一页')).toBeDisabled();
  expect(screen.getByText('VISIT_TITLE')).toBeVisible();
  rerender(<DocumentReader studio={{ ...studio, enabled: false }} zh />);
  expect(screen.getByText(strings.get('VISIT_TITLE'))).toBeVisible();
  expect(screen.queryByText('法国')).toBeNull();
});
