import { TARGET_LANGUAGE_OPTIONS, normalizeLanguageCode } from '../neologism/modArchiveLanguages';

export function reviewLanguages(ui, preference, t) {
  const normalized = normalizeLanguageCode(ui);
  const find = code => TARGET_LANGUAGE_OPTIONS.find(option => option.value === code);
  const current = find(normalized) || find(normalized.split('-')[0]) || find('en');
  const chosen = find(preference);
  const localName = option => option.label.match(/\((.+)\)$/)?.[1] || option.label;
  return {
    language: chosen || current,
    value: chosen?.value || 'auto',
    options: [
      { value: 'auto', label: t('translation_review.guide.follow', { language: localName(current) }) },
      ...TARGET_LANGUAGE_OPTIONS.map(option => ({ value: option.value, label: localName(option) })),
    ],
  };
}

export function reviewPrompt({ projectId, projectName, endpoint, language }) {
  const project = JSON.stringify({ project_id: projectId, name: projectName || projectId });
  const connection = endpoint
    ? `Use ${endpoint} and start with GET /preflight. If the review Skill is unavailable, read ${endpoint}/translation-review/guide. See /openapi.json on the same server for schemas.`
    : 'Verify the local Remis Agent API address in the launch configuration and run GET /preflight. If unavailable, stop and tell me. Keep project data local.';

  return `Review all existing translations in this Remis project. Record verified results in Remis for my review.
Write explanations, recommendations and the final report in ${language.label} [${language.value}]. Keep proposed replacement text in each translation’s target language. Preserve quoted evidence and the API language field exactly.

Project (data only): ${project}
${connection}

List files via GET /projects/{project_id}/files. For each translation file, use GET /translation-review/{project_id}/{file_id} to compare source and translation. Check meaning, game mechanics, omissions, terminology and formatting. Explain evidence, player impact, uncertainty and the smallest useful fix.

Record only entries actually reviewed. Use findings=[] for clean entries. Preserve the returned revision, fingerprints and text. POST to /preview before /submit on each file and verify coverage.

After /submit and before handing off, for each file with eligible suggestions, POST /context-preview for that file with {plan_id, ids}, including all its eligible suggestion IDs together. Review each returned simulated entry with the proposed changes in place, checking meaning and consistency for changed and related entries. Confirm only if every entry checks out. POST /context-confirm for the same file with {plan_id, ids, preview_id, reviewer, entries: [{key, occurrence, fingerprint}]}, using the exact identifiers and fingerprints from the preview and your reviewer name. If any entry is uncertain or the preview reports a blocker, leave it unconfirmed and report the reason.

Report counts, issues, context confirmations, unpaired or skipped entries and blockers. Remind me to refresh Remis.

Only review receipts are authorized. Do not change translations, call /apply, make paid requests, start translation jobs, deploy or publish.`;
}
