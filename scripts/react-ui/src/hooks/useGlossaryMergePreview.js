import { useLayoutEffect, useState } from 'react';
import { useRequestScope } from './useRequestScope';

export function useGlossaryMergePreview({
  selectedIds, mergeOptions, mergeOpened, setMergeOpened, onPreviewMerge, onStartMerge,
}) {
  const [result, setResult] = useState(null);
  const { begin, invalidate } = useRequestScope();
  const key = JSON.stringify([selectedIds, mergeOptions]);
  const mergePreview = mergeOpened && result?.key === key ? result.preview : null;

  useLayoutEffect(() => {
    setResult(null);
    return invalidate;
  }, [invalidate, key, mergeOpened]);

  const previewMerge = async () => {
    const current = begin('merge');
    const preview = await onPreviewMerge(selectedIds, mergeOptions);
    if (current() && preview) setResult({ key, preview });
  };

  const startMerge = async () => {
    if (!mergePreview) return;
    const current = begin('merge');
    if (await onStartMerge(selectedIds, mergeOptions) && current()) setMergeOpened(false);
  };

  return { mergePreview, previewMerge, startMerge };
}
