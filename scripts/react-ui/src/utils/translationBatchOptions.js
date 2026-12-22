export function translationBatchOptions(t) {
  return [
    { value: '', label: t('translation_page.translation_limit_auto', { defaultValue: 'Auto (Recommended)' }) },
    ...['5', '10', '20', '40', '60', '96', '120'].map((value) => ({ value, label: value })),
  ];
}
