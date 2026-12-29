import React, { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useSearchParams } from 'react-router';
import {
  ActionIcon, Alert, Button, Group, Loader, Paper, Progress, Select,
  Stack, Text, TextInput, Title, UnstyledButton,
} from '@mantine/core';
import { IconChecks, IconChevronLeft, IconChevronRight, IconExternalLink, IconRefresh, IconSearch } from '@tabler/icons-react';
import api from '../utils/api';
import { normalizeArrayPayload } from '../utils/payload';
import { readProofreadingSession } from '../hooks/proofreadingSession';
import { useProjectReview } from '../hooks/useProjectReview';
import { isApplicableReview } from '../hooks/useTranslationReview';
import { FindingDetail } from '../components/proofreading/TranslationReviewFindings';
import ReviewGuide from '../components/proofreading/ReviewGuide';
import TranslationReviewHistory from '../components/proofreading/TranslationReviewHistory';
import styles from './TranslationReviewPage.module.css';

function useProjects() {
  const [projects, setProjects] = useState(null);
  const [attempt, retry] = useState(0);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    api.get('/api/projects?status=active', { signal: controller.signal, silent: true }).then(({ data }) => {
      if (!controller.signal.aborted) setProjects(normalizeArrayPayload(data, ['projects', 'items', 'data', 'results'])
        .filter(p => p?.project_id).map(p => ({ value: String(p.project_id), label: p.name })));
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [attempt]);
  return { projects, failed, reload: () => retry(n => n + 1) };
}

function reviewItems(files) {
  return files.flatMap(file => (file.view?.findings || []).map(finding => {
    const ready = !file.draftBlocked && !file.view.write_blocked && isApplicableReview(finding);
    const open = !finding.stale && ['pending', 'accepted'].includes(finding.status);
    return { file, finding, ready, group: ready ? 'ready' : open ? 'manual' : 'closed',
      id: file.fileId + '/' + finding.id };
  })).sort((a, b) => Number(b.ready) - Number(a.ready));
}

function choices(items) {
  const groups = new Map();
  for (const { file, finding, ready } of items) {
    if (!ready) continue;
    if (!groups.has(file.fileId)) groups.set(file.fileId, []);
    groups.get(file.fileId).push(finding.id);
  }
  return Array.from(groups, ([fileId, ids]) => ({ fileId, ids }));
}

function preReviewedRelatedCount(files, selection) {
  const byId = new Map(files.map(file => [file.fileId, file]));
  let related = null;
  for (const { fileId, ids } of selection) {
    const file = byId.get(fileId);
    const contextReview = file?.view?.context_review;
    // The server attaches the confirmation to the file's full eligible set.
    if (contextReview && ids.length === file.applicable.length) {
      related = (related ?? 0) + contextReview.related;
    }
  }
  return related;
}

function Results({ files, results }) {
  const { t } = useTranslation();
  const byId = new Map(files.map(f => [f.fileId, f.filename]));
  const saved = results.filter(r => r.code === 'saved').reduce((n, r) => n + r.count, 0);
  const errors = results.filter(r => r.code !== 'saved');
  return (
    <div role="status" className={styles.results}>
      {saved > 0 && <Text size="sm" c="teal">{t('translation_review.feedback.saved', { count: saved })}</Text>}
      {errors.map(({ fileId, code }) => (
        <Text key={fileId || code} size="sm" c="orange">
          {byId.get(fileId)} {t(code === 'draft_blocked' ? 'translation_review.save_block.dirty'
            : 'translation_review.feedback.' + code)}
        </Text>
      ))}
    </div>
  );
}

function Queue({ items, current, select }) {
  const { t } = useTranslation();
  const offset = Math.floor(Math.max(0, items.findIndex(i => i.id === current)) / 60) * 60;
  const list = React.useRef(null);
  useEffect(() => {
    list.current?.querySelector('[aria-pressed="true"]')?.scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
  }, [current]);
  return (
    <div ref={list} className={styles.queue}>
      {items.slice(offset, offset + 60).map(({ file, finding: f, group, id }) => (
        <UnstyledButton key={id} className={styles.item} aria-pressed={current === id}
          onClick={() => select(id)}>
          <Group gap={6} justify="space-between">
            <Text size="xs" fw={700} c={group === 'ready' ? 'teal' : 'dimmed'}>
              {t('translation_review.category.' + f.category)}
            </Text>
            <Text size="xs" c="dimmed">{t('translation_review.' + (
              group !== 'closed' ? group : f.status === 'applied' || !f.stale ? 'status.' + f.status : 'stale'
            ))}</Text>
          </Group>
          <Text fw={600} size="sm" lineClamp={2} my={5}>{f.target}</Text>
          <Text size="sm" c="dimmed" lineClamp={2}>{f.suggestion || f.reason}</Text>
          <Text size="xs" mt={6} c="dimmed" truncate>{file.filename}</Text>
        </UnstyledButton>
      ))}
      {!items.length && <Text p="md" c="dimmed">{t('translation_review.no_results')}</Text>}
      {items.length > 60 && (
        <Group p="xs" justify="center">
          <ActionIcon variant="default" aria-label={t('glossary_previous_page')} disabled={!offset}
            onClick={() => { select(items[offset - 60].id); }}><IconChevronLeft /></ActionIcon>
          {offset / 60 + 1} / {Math.ceil(items.length / 60)}
          <ActionIcon variant="default" aria-label={t('glossary_next_page')} disabled={offset + 60 >= items.length}
            onClick={() => { select(items[offset + 60].id); }}><IconChevronRight /></ActionIcon>
        </Group>
      )}
    </div>
  );
}

function Detail({ item, projectId, review, items, select }) {
  const { t } = useTranslation();
  const { file, finding } = item;
  const index = items.indexOf(item);
  const [open, setOpen] = useState(false);
  const params = new URLSearchParams({ projectId, fileId: file.fileId, entryKey: finding.key });
  return (
    <Stack gap="sm" className={styles.detail}>
      <Group justify="space-between" gap="xs">
        <Group gap="xs">
          <ActionIcon aria-label={t('translation_review.previous')} variant="default" disabled={!index}
            onClick={() => select(items[index - 1].id)}><IconChevronLeft size={16} /></ActionIcon>
          <Text size="sm">{index + 1} / {items.length}</Text>
          <ActionIcon aria-label={t('translation_review.next')} variant="default" disabled={index === items.length - 1}
            onClick={() => select(items[index + 1].id)}><IconChevronRight size={16} /></ActionIcon>
        </Group>
        <Text size="sm" ff="monospace" c="dimmed">{finding.key} · {t('translation_review.occurrence', { occurrence: finding.occurrence })}</Text>
        <Button component={Link} size="xs" variant="subtle" to={'/proofreading?' + params}
          rightSection={<IconExternalLink size={15} />}>{t('translation_review.go_editor')}</Button>
      </Group>
      {finding.status !== 'pending' && <Text size="sm" fw={600}>{t('translation_review.status.' + finding.status)}</Text>}
      {file.draftBlocked && <Alert color="orange">{t('translation_review.save_block.dirty')}</Alert>}
      <FindingDetail finding={finding} busy={review.busy} canApply={item.ready}
        onDecide={(...args) => review.decide(file.fileId, ...args)}
        onSave={ids => review.save(file.fileId, ids)} />
      <Button variant="subtle" size="xs" style={{ alignSelf: 'start' }} aria-expanded={open} onClick={() => setOpen(!open)}>
        {t('translation_review.history.title')}
      </Button>
      {open && <TranslationReviewHistory key={file.view.plan_id} projectId={projectId} fileId={file.fileId} />}
    </Stack>
  );
}

function ProjectReview({ projectId, projects, change }) {
  const { t } = useTranslation();
  const review = useProjectReview(projectId);
  const { files, busy, loadCancelled, progress, refresh, cancelLoad, results } = review;
  const [filter, setFilter] = useState('all');
  const [query, setQuery] = useState('');
  const [fileId, setFileId] = useState(null);
  const [selected, select] = useState(null);
  const all = useMemo(() => reviewItems(files), [files]);
  const scope = all.filter(({ file, finding: f }) => (!fileId || file.fileId === fileId)
    && [f.key, f.source, f.target, f.replacement, f.reason].some(v => v?.toLowerCase().includes(query.trim().toLowerCase())));
  const items = scope.filter(i => filter === 'all' || i.group === filter);
  const current = items.find(i => i.id === selected) || items[0];
  const selection = choices(items);
  const related = preReviewedRelatedCount(files, selection);
  const count = selection.reduce((n, f) => n + f.ids.length, 0);
  const total = field => files.reduce((n, f) => n + (f.view?.coverage?.[field] || 0), 0);
  const hasReadError = loadCancelled || files.some(f => f.error);
  const showIntro = !busy && !all.length && !total('reviewed') && !results.length && !hasReadError;
  const guide = <ReviewGuide projectId={projectId} projectName={projects.find(p => p.value === projectId)?.label}
    empty={showIntro} onRefresh={refresh} busy={busy} />;
  const reset = setter => value => { select(null); setter(value); };
  return (
    <div className={styles.page}>
      <Group justify="space-between">
        <Group gap="sm">
          <Title order={2}>{t('translation_review.title')}</Title>
          <Select aria-label={t('translation_review.project')} searchable allowDeselect={false}
            data={projects} value={projectId} onChange={change} disabled={busy === 'apply' || busy === 'decision'} className={styles.project} />
          <ActionIcon variant="default" size="lg" aria-label={t('translation_review.refresh')}
            title={t('translation_review.refresh')} onClick={() => refresh()} disabled={Boolean(busy)}><IconRefresh size={18} /></ActionIcon>
          {!showIntro && guide}
        </Group>
        <Group gap="sm">
          {related !== null && (
            <Text size="sm" c="dimmed">
              {related > 0 ? t('translation_review.context_review_related', { count: related })
                : t('translation_review.context_review_no_related')}
            </Text>
          )}
          <Button color="teal" size="md" leftSection={<IconChecks size={20} />} disabled={!count || Boolean(busy)}
            loading={busy === 'apply'} onClick={() => review.saveAll(selection)}>
            {t('translation_review.save_project', { count })}
          </Button>
        </Group>
      </Group>
      <Group justify="space-between" gap="xs">
        <Group gap="xs">
          <Text size="sm" fw={600}>{t('translation_review.coverage.title', { reviewed: total('reviewed'), total: total('total') })}</Text>
          <Progress w={90} value={100 * total('reviewed') / (total('total') || 1)} color="teal" />
          <Text c="dimmed" size="sm">{t('translation_review.source_files', { count: files.length })}</Text>
        </Group>
        <Text c="dimmed" size="sm">{t(query || fileId || filter !== 'all' ? 'translation_review.scope' : 'translation_review.batch')}</Text>
      </Group>
      {(busy || loadCancelled) && <Group gap="xs">
        {busy ? <Group gap="xs" role="status"><Loader size="xs" />
          {t(busy === 'apply' ? 'translation_review.saving' : 'translation_review.loading')} {progress.done} / {progress.total}
        </Group> : <Text size="sm" c="dimmed" role="status">{t('task_center.status.cancelled')}</Text>}
        {busy === 'load' && <Button variant="subtle" size="compact-sm" onClick={cancelLoad}>{t('cancel')}</Button>}
      </Group>}
      {total('unpaired') > 0 && <Text c="orange" size="sm">{t('translation_review.coverage.unpaired', { count: total('unpaired') })}</Text>}
      {!!results.length && <Results results={results} files={files} />}
      {files.some(f => f.error) && <Text c="orange" size="sm">{t('translation_review.feedback.load_failed')} {files.filter(f => f.error).map(f => f.filename).join(', ')}</Text>}
      {showIntro && guide}
      {!busy && !showIntro && !all.length && !results.length && !hasReadError && (
        <Paper withBorder p="xl" ta="center">{t(total('reviewed') ? 'translation_review.empty' : 'translation_review.no_records')}</Paper>
      )}
      {!!all.length && <div className={styles.columns}>
        <Paper withBorder className={styles.rail}>
          <Stack p="sm" gap="xs">
            <TextInput leftSection={<IconSearch size={16} />} placeholder={t('translation_review.search')}
              aria-label={t('translation_review.search')} value={query} onChange={e => reset(setQuery)(e.target.value)} />
            {files.length > 1 && <Select clearable searchable placeholder={t('translation_review.all_files')}
              aria-label={t('translation_review.all_files')} value={fileId} onChange={reset(setFileId)}
              data={files.map(f => ({ value: f.fileId, label: f.filename }))} />}
            <Group gap={4}>
              {['all', 'ready', 'manual'].map(k => (
                <Button key={k} size="compact-xs" variant={filter === k ? 'light' : 'subtle'}
                  color={filter === k ? 'teal' : 'gray'} aria-pressed={filter === k} onClick={() => reset(setFilter)(k)}>
                  {t('translation_review.' + k)} {k === 'all' ? scope.length : scope.filter(i => i.group === k).length}
                </Button>
              ))}
            </Group>
          </Stack>
          <Queue key={[filter, fileId, query].join('/')} items={items} current={current?.id} select={select} />
        </Paper>
        <Paper withBorder className={styles.body} key={current?.id}>
          {current && <Detail key={current.id} item={current} projectId={projectId} review={review} items={items} select={select} />}
        </Paper>
      </div>}
    </div>
  );
}

export default function TranslationReviewPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const { projects, failed, reload } = useProjects();
  const preferred = params.get('projectId') || readProofreadingSession()?.projectId;
  const id = projects?.find(p => p.value === preferred)?.value || projects?.[0]?.value;
  if (failed) return <Alert color="orange">{t('translation_review.feedback.load_failed')} <Button onClick={reload}>{t('translation_review.refresh')}</Button></Alert>;
  if (!projects) return <Loader />;
  if (!id) return <Alert>{t('translation_review.project_empty')}</Alert>;
  return <ProjectReview key={id} projectId={id} projects={projects} change={projectId => setParams({ projectId })} />;
}
