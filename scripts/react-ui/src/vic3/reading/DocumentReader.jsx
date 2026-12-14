import React, { useMemo, useState } from 'react';
import { SampleText } from './SampleText';
import { makeReader } from './samples';
import styles from './document.module.css';

const PAGE_SIZE = 30;

function Passage({ entry, studio, zh }) {
  const [key, text] = entry;
  const { language, strings, samples, enabled } = studio;
  const parts = enabled && makeReader({ language, strings, values: samples.values, customKeys: studio.catalog?.customKeys }).parts(text);
  return <article>
    <header>{key}</header>
    {enabled ? <>
      <SampleText parts={parts} edit={samples.edit} />
      <details>
        <summary>{zh ? '查看原文' : 'Show original'}</summary>
        <code>{text}</code>
      </details>
    </> : <code>{text}</code>}
  </article>;
}

export default function DocumentReader({ studio, zh }) {
  const { strings, enabled, setEnabled, samples } = studio;
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(0);
  const entries = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return [...strings].filter(([key, text]) => !needle ||
      key.toLowerCase().includes(needle) || text.toLowerCase().includes(needle));
  }, [strings, query]);
  const start = page * PAGE_SIZE;
  const label = zh ? '搜索键名或原始文本' : 'Search keys or original text';

  return <section className={styles.reader} data-testid="document-reader">
    <div className={styles.toolbar}>
      <input type="search" placeholder={label} aria-label={label} value={query}
        onChange={e => { setPage(0); setQuery(e.target.value); }} />
      <label><input type="checkbox" checked={enabled} onChange={e => setEnabled(e.target.checked)} />
        {zh ? '用例值试读' : 'Use sample values'}</label>
      <span>{entries.length ? start + 1 : 0}–{Math.min(start + PAGE_SIZE, entries.length)} / {entries.length}</span>
      <button type="button" disabled={!page} onClick={() => setPage(page - 1)}>{zh ? '上一页' : 'Previous'}</button>
      <button type="button" disabled={start + PAGE_SIZE >= entries.length} onClick={() => setPage(page + 1)}>
        {zh ? '下一页' : 'Next'}</button>
    </div>
    <p>{zh ? '点击带下划线的词可设置例值。琥珀色表示尚无例值。' : 'Click an underlined word to set its sample. Amber marks missing samples.'}
      {samples.temporary && (zh ? ' 例值仅本次有效。' : ' Samples are temporary.')}</p>
    <div className={styles.entries} key={page + '/' + query}>
      {!entries.length && <p>{strings.size
        ? (zh ? '没有匹配的条目。' : 'No matching entries.')
        : (zh ? '未找到本地化条目，请检查文件编码和格式。' : 'No localization entries found. Check the encoding and format.')}</p>}
      {entries.slice(start, start + PAGE_SIZE).map(entry =>
        <Passage key={entry[0]} entry={entry} studio={studio} zh={zh} />)}
    </div>
  </section>;
}
