import { act, renderHook } from '@testing-library/react';
import { expect, it } from 'vitest';
import { useGlossaryHealthApproval } from './useGlossaryHealthApproval';

it('requires new model approval when provider, model, or language changes', () => {
  const local = {
    opened: true, selectedIds: [1, 2], targetLang: 'en', provider: 'ollama',
    model: 'local-model', concurrencyLimit: '1', includeAiAdvice: true,
  };
  const { result, rerender } = renderHook(useGlossaryHealthApproval, { initialProps: local });
  const approve = () => {
    act(() => result.current.setConfirmed(true));
    expect(result.current.canStart).toBe(true);
  };
  approve();
  const cloud = { ...local, provider: 'openai', model: 'cloud-model' };
  rerender(cloud);
  expect(result.current.confirmed).toBe(false);
  expect(result.current.canStart).toBe(false);
  approve();
  rerender({ ...cloud, model: 'another-model' });
  expect(result.current.canStart).toBe(false);
  approve();
  rerender({ ...cloud, model: 'another-model', targetLang: 'fr' });
  expect(result.current.canStart).toBe(false);
  rerender(local);
  expect(result.current.confirmed).toBe(false);
});
