import { Fragment, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { ActionIcon, Button, Group, Paper, Stack, Text } from '@mantine/core';
import { useSessionStorage } from '@mantine/hooks';
import { IconChevronLeft, IconChevronRight } from '@tabler/icons-react';
import { useTranslation } from 'react-i18next';
import styles from './ReviewComparison.module.css';

const gameMarkup = /\$[^$\r\n]+\$|\[(?:[^[\]\r\n]|\[[^[\]\r\n]*\])+\]|@[\w.-]+!|#!|#[\w.-]+;?|§[0-9A-Za-z!]|\\[nrt"\\]|<[^<>\r\n]+>|\{[^{}\r\n]+\}|%(?:\d+\$)?[A-Za-z]/gu;
const eastAsianText = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}]/u;
const words = new Intl.Segmenter(undefined, { granularity: 'word' });
const graphemes = new Intl.Segmenter(undefined, { granularity: 'grapheme' });
const maxEditDistance = 256;
const maxAlignmentCells = 2_000_000;

function appendTextTokens(tokens, text) {
  for (const { segment } of words.segment(text)) {
    if (eastAsianText.test(segment)) {
      for (const grapheme of graphemes.segment(segment)) tokens.push(grapheme.segment);
    } else {
      tokens.push(segment);
    }
  }
}

function tokenize(text) {
  const tokens = [];
  let cursor = 0;
  for (const match of text.matchAll(gameMarkup)) {
    appendTextTokens(tokens, text.slice(cursor, match.index));
    tokens.push(match[0]);
    cursor = match.index + match[0].length;
  }
  appendTextTokens(tokens, text.slice(cursor));
  return tokens;
}

function takesInsertion(frontier, diagonal, edits, offset) {
  return diagonal === -edits || (
    diagonal !== edits && frontier[offset + diagonal - 1] < frontier[offset + diagonal + 1]
  );
}

function markAligned(trace, x, y, offset, start, before, after) {
  for (let edits = trace.length - 1; edits > 0; edits -= 1) {
    const diagonal = x - y;
    const frontier = trace[edits];
    const insertion = takesInsertion(frontier, diagonal, edits, offset);
    const previousDiagonal = diagonal + (insertion ? 1 : -1);
    const previousX = frontier[offset + previousDiagonal];
    const previousY = previousX - previousDiagonal;
    before.fill(1, start + previousX + (insertion ? 0 : 1), start + x);
    after.fill(1, start + previousY + (insertion ? 1 : 0), start + y);
    x = previousX;
    y = previousY;
  }
  before.fill(1, start, start + x);
  after.fill(1, start, start + y);
}

function alignSmallMatrix(left, right, start, before, after) {
  const width = right.length + 1;
  const sizes = new Uint16Array((left.length + 1) * width);
  for (let x = left.length - 1; x >= 0; x -= 1) {
    for (let y = right.length - 1; y >= 0; y -= 1) {
      const cell = x * width + y;
      sizes[cell] = left[x] === right[y]
        ? sizes[cell + width + 1] + 1
        : Math.max(sizes[cell + width], sizes[cell + 1]);
    }
  }
  let x = 0;
  let y = 0;
  while (x < left.length && y < right.length) {
    if (left[x] === right[y]) {
      before[start + x] = 1;
      after[start + y] = 1;
      x += 1;
      y += 1;
    } else if (sizes[(x + 1) * width + y] >= sizes[x * width + y + 1]) {
      x += 1;
    } else {
      y += 1;
    }
  }
}

function alignMiddle(left, right, start, before, after) {
  if (!left.length || !right.length) return;

  if ((left.length + 1) * (right.length + 1) <= maxAlignmentCells) {
    alignSmallMatrix(left, right, start, before, after);
    return;
  }
  if (Math.abs(left.length - right.length) > maxEditDistance) return;

  // Myers alignment handles small edits across long entries without a large matrix.
  // If the edit distance also exceeds its work limit, keep the shared edges.
  const limit = Math.min(maxEditDistance, left.length + right.length);
  const offset = limit + 1;
  const frontier = new Int32Array(2 * offset + 1);
  const trace = [];
  for (let edits = 0; edits <= limit; edits += 1) {
    trace.push(frontier.slice());
    for (let diagonal = -edits; diagonal <= edits; diagonal += 2) {
      const slot = offset + diagonal;
      let x = takesInsertion(frontier, diagonal, edits, offset) ? frontier[slot + 1] : frontier[slot - 1] + 1;
      let y = x - diagonal;
      while (x < left.length && y < right.length && left[x] === right[y]) {
        x += 1;
        y += 1;
      }
      if (x === left.length && y === right.length) {
        markAligned(trace, x, y, offset, start, before, after);
        return;
      }
      frontier[slot] = x;
    }
  }
}

function ranges(tokens, unchanged) {
  const result = [];
  let start = 0;
  let alignedCount = 0;
  for (let end = 1; end <= tokens.length; end += 1) {
    if (unchanged[start] === unchanged[end]) continue;
    const text = tokens.slice(start, end).join('');
    const changed = unchanged[start] === 0;
    result.push({ start, text, changed, anchor: alignedCount });
    if (!changed) alignedCount += end - start;
    start = end;
  }
  return result;
}

function compare(target, replacement) {
  const left = tokenize(target);
  const right = tokenize(replacement);
  const before = new Uint8Array(left.length);
  const after = new Uint8Array(right.length);
  const sharedLength = Math.min(left.length, right.length);
  let start = 0;
  let suffix = 0;
  while (start < sharedLength && left[start] === right[start]) start += 1;
  while (start + suffix < sharedLength && left.at(-suffix - 1) === right.at(-suffix - 1)) suffix += 1;
  before.fill(1, 0, start);
  after.fill(1, 0, start);
  before.fill(1, left.length - suffix);
  after.fill(1, right.length - suffix);
  alignMiddle(left.slice(start, left.length - suffix), right.slice(start, right.length - suffix), start, before, after);
  const beforeRuns = ranges(left, before);
  const afterRuns = ranges(right, after);
  // The number of aligned tokens before an edit identifies it across both columns.
  const changedAnchors = [...beforeRuns, ...afterRuns].filter(run => run.changed).map(run => run.anchor);
  const anchors = [...new Set(changedAnchors)].sort((a, b) => a - b);
  return { before: beforeRuns, after: afterRuns, anchors };
}

function readableText(text) {
  return text?.split(/(\\n|\\\\)/u).map((part, index) => part === '\\n'
    ? <span key={index} className={styles.lineEscape}>{part}</span>
    : part);
}

function scrollToChange(grid, anchor) {
  const edits = grid.querySelectorAll('[data-review-change="' + anchor + '"]');
  for (const edit of edits) {
    const pane = edit.closest('[data-review-text]');
    const editTop = edit.getBoundingClientRect().top - pane.getBoundingClientRect().top;
    pane.scrollTop += editTop - pane.clientHeight / 3;
    if (edits.length === 1) {
      const other = [...grid.querySelectorAll('[data-review-text]')].find(node => node !== pane);
      if (other) other.scrollTop = pane.scrollTop * other.scrollHeight / Math.max(1, pane.scrollHeight);
    }
  }
}

function ComparisonField({ field, value, runs, activeAnchor }) {
  const { t } = useTranslation();
  const labelId = useId();
  const Edit = field === 'target' ? 'del' : 'ins';

  return (
    <Paper component="section" aria-labelledby={labelId} withBorder p="xs" className={styles.field}>
      <Text id={labelId} component="div" size="xs" fw={600} c="dimmed">
        {t('translation_review.field.' + field)}
      </Text>
      <Text component="div" size="sm" className={styles.value} dir="auto" data-review-text>
        {runs ? runs.map(({ start, text, changed, anchor }) => changed ? (
          <Edit key={start} data-review-change={anchor} data-active={anchor === activeAnchor || undefined}>
            {readableText(text)}
          </Edit>
        ) : <Fragment key={start}>{readableText(text)}</Fragment>) : readableText(value)}
      </Text>
    </Paper>
  );
}

function ChangeNavigation({ index, count, translationId, onGo }) {
  const { t } = useTranslation();
  const previous = t('translation_review.previous_change');
  const next = t('translation_review.next_change');

  return (
    <Group gap={4} wrap="nowrap">
      <ActionIcon
        type="button"
        size="sm"
        variant="subtle"
        title={previous}
        aria-label={previous}
        aria-controls={translationId}
        disabled={index <= 0}
        onClick={() => onGo(index - 1)}
      >
        <IconChevronLeft size={15} />
      </ActionIcon>
      <Text size="xs" c="dimmed" aria-live="polite" aria-atomic="true">
        {t('translation_review.change_position', { current: index === -1 ? '–' : index + 1, total: count })}
      </Text>
      <ActionIcon
        type="button"
        size="sm"
        variant="subtle"
        title={next}
        aria-label={next}
        aria-controls={translationId}
        disabled={index === count - 1}
        onClick={() => onGo(index + 1)}
      >
        <IconChevronRight size={15} />
      </ActionIcon>
    </Group>
  );
}

export default function ReviewComparison({ finding }) {
  const { t } = useTranslation();
  const [showDiff, setShowDiff] = useSessionStorage({
    key: 'remis.translationReview.showDiff',
    defaultValue: false,
    getInitialValueInEffect: false,
  });
  const [selection, setSelection] = useState(null);
  const translationId = useId();
  const grid = useRef(null);
  const { source, target, replacement } = finding;
  const hasReplacement = typeof replacement === 'string' && replacement.trim() !== '' && replacement !== target;
  const hasTarget = typeof target === 'string' && (target !== '' || hasReplacement);
  const canCompare = hasTarget && hasReplacement;
  const diff = useMemo(
    () => canCompare && showDiff ? compare(target, replacement) : null,
    [canCompare, showDiff, target, replacement],
  );
  const currentChange = diff && selection?.diff === diff ? selection.index : 0;
  const activeAnchor = diff?.anchors[currentChange];

  useLayoutEffect(() => {
    if (grid.current && activeAnchor !== undefined) scrollToChange(grid.current, activeAnchor);
  }, [diff, activeAnchor]);

  const goTo = index => setSelection({ diff, index });

  return (
    <Stack gap="xs">
      {source != null && source !== '' && <ComparisonField field="source" value={source} />}
      {canCompare && (
        <Group gap="xs" justify="flex-end">
          {diff?.anchors.length > 1 && (
            <ChangeNavigation
              index={currentChange}
              count={diff.anchors.length}
              translationId={translationId}
              onGo={goTo}
            />
          )}
          <Button
            type="button"
            size="compact-sm"
            variant="light"
            aria-pressed={showDiff}
            aria-controls={translationId}
            onClick={() => setShowDiff(!showDiff)}
          >
            {t(showDiff ? 'translation_review.hide_diff' : 'translation_review.show_diff')}
          </Button>
        </Group>
      )}
      {(hasTarget || hasReplacement) && (
        <div className={styles.translations} id={translationId} ref={grid}>
          {hasTarget && <ComparisonField field="target" value={target} runs={diff?.before} activeAnchor={activeAnchor} />}
          {hasReplacement && (
            <ComparisonField field="replacement" value={replacement} runs={diff?.after} activeAnchor={activeAnchor} />
          )}
        </div>
      )}
    </Stack>
  );
}
