import { useLayoutEffect, useState } from 'react';

export function useGlossaryHealthApproval({ opened, selectedIds, targetLang, provider, model, concurrencyLimit, includeAiAdvice }) {
  const [approval, setApproval] = useState(null);
  const key = JSON.stringify([selectedIds, targetLang, provider, model, concurrencyLimit, includeAiAdvice]);
  const confirmed = opened && approval === key;
  const canStart = !includeAiAdvice || Boolean(targetLang && provider && model && confirmed);

  useLayoutEffect(() => { setApproval(null); }, [key, opened]);

  return { confirmed, canStart, setConfirmed: (checked) => setApproval(checked ? key : null) };
}
