import React from 'react';
import { IconChevronRight } from '@tabler/icons-react';
import { SampleText } from './reading/SampleText';
import { makeReader } from './reading/samples';
import PreviewFlags from './PreviewFlags';
import { inlineIcons } from './InlineIcons';
import SampleRanking from './SampleRanking';
import styles from './studio.module.css';

function labelFor(node, zh) {
  if (node.sampleLabel) return node.sampleLabel;
  const key = node.name || node.props.text || node.props.raw_text || node.type;
  if (/\.GetTitle\]|^DELEGATION_TITLE$/.test(key)) return zh ? '标题' : 'Title';
  if (key === 'EVENT_WINDOW_EVENT_LOCATION') return zh ? '地点' : 'Location';
  if (key === 'description') return zh ? '正文' : 'Description';
  if (key === 'flavortext') return zh ? '叙述' : 'Flavor text';
  if (key === '[EventOption.GetText]') return zh ? '选项' : 'Option';
  return key;
}

function Reading({ studio, zh }) {
  const { scene, enabled, setEnabled, samples, event, catalog, language, draft, setDraft } = studio;
  const parts = makeReader({ language, values: samples.values, strings: studio.strings, customKeys: catalog.customKeys }).parts(draft);
  const lines = scene.labels.filter(l => l.node.text.trim());
  return (
    <section data-testid="gui-reading" className={styles.reading}>
      <label className={styles.toggle}>
        <input type="checkbox" checked={enabled} onChange={e => setEnabled(e.target.checked)} />
        {zh ? '用例值试读' : 'Use sample values'}
      </label>
      <p className={styles.note}>{zh
        ? '点击带下划线的词自定义例值。琥珀色表示仍需你填写。试读不会改动译文。'
        : 'Click an underlined word to set its value. Amber expressions still need a sample. Translations stay intact.'}</p>
      {samples.temporary && <p role="status">{zh ? '例值仅本次有效' : 'Session only'}</p>}
      {scene.ranking && <SampleRanking studio={studio} zh={zh} />}
      <PreviewFlags studio={studio} zh={zh} />
      <div className={styles.lines}>
        {lines.slice(0, 100).map(({ node, parts, brokenEnd }, i) => (
          <div className={styles.sentence} key={i}>
            <small title={node.props.text || node.props.raw_text}>{labelFor(node, zh)}</small>
            {enabled ? <SampleText parts={parts} edit={samples.edit}
              renderText={inlineIcons(node.textIcons, scene.textures)} /> : <code>{node.text}</code>}
            {brokenEnd && <div className={styles.sampleBadge}>{zh
              ? '原词条末尾是 #，可能缺少 !。试读中按 #! 显示。'
              : 'Possible missing ! after the final #. Previewed as #!.'}</div>}
          </div>
        ))}
        {lines.length > 100 && <p>{zh ? '仅列出前 100 段' : 'Showing the first 100 labels'}</p>}
        {!lines.length && <p>{zh ? '当前控件没有可读文本' : 'No text in this widget'}</p>}
      </div>
      {event && <p className={styles.note}>{event.file} · {event.line}</p>}
      <details open={!!catalog.demo || !!draft} className={styles.details}>
        <summary>{zh ? '粘贴一句话试读' : 'Try another sentence'}</summary>
        <textarea value={draft} onChange={e => setDraft(e.target.value)}
          placeholder={zh ? '粘贴含 [ROOT.…] 或 $…$ 的原文或译文' : 'Paste a sentence containing [ROOT.…] or $…$'}
          maxLength={16000} rows={3} />
        {catalog.demo
          ? <p className={styles.note}>{zh ? '输入后会替换示例正文，清空即可还原。' : 'Clear this field to restore the example.'}</p>
          : <SampleText parts={parts} edit={samples.edit} />}
      </details>
    </section>
  );
}

function Inspector({ box, catalog, zh }) {
  const { node } = box;
  const file = catalog.definitions.get(node.file);
  const props = Object.entries(node.props).filter(([key]) => !/^on/.test(key));
  return (
    <section className={styles.inspector}>
      <h3>{node.name || node.type}</h3>
      <p>{node.type} · {node.kind}</p>
      <div className={styles.coords}>
        {['x', 'y', 'w', 'h'].map(key => <span key={key}>{key.toUpperCase()} <b>{Math.round(box[key])}</b></span>)}
      </div>
      <h4>{zh ? '定义位置' : 'Declared at'}</h4>
      <code>{node.file}:{node.line}</code>
      {file && <pre>{file.split(/\r?\n/).slice(node.line - 1, node.line + 6).join('\n')}</pre>}
      <h4>{zh ? '展开后的属性' : 'Resolved properties'}</h4>
      <dl>{props.map(([key, value]) => (
        <div key={key}><dt>{key}</dt><dd>{Array.isArray(value) ? value.join('  ') : value}</dd></div>
      ))}</dl>
    </section>
  );
}

function Notes({ scene, zh, onInspect }) {
  const filtered = new Map();
  for (const item of scene.diagnostics) {
    const key = item.code + ' ' + item.message;
    if (!filtered.has(key)) filtered.set(key, item);
  }
  return (
    <section className={styles.diagnostics}>
      {scene.media.length > 0 && <p className={styles.note}>
        {zh ? '以下肖像、图标和视频静帧仅用于排版示意。' : 'These sample portraits, icons and video stills are for layout only.'}
      </p>}
      {scene.media.map((m, i) => <code key={i}>{m.source || m.kind} → {m.path}</code>)}
      {!filtered.size && <p>{zh ? '未发现静态解析问题。' : 'No static issues detected.'}</p>}
      {[...filtered.values()].slice(0, 150).map((item, index) => (
        <div key={index}>
          <small>{item.code}</small>
          <p>{item.message}</p>
          {item.box ? <button onClick={() => onInspect(item.box)}>{item.file}:{item.line}<IconChevronRight /></button>
            : <code>{item.file}:{item.line}</code>}
        </div>
      ))}
      {filtered.size > 150 && <p>{zh ? '仅列出前 150 项' : 'Showing the first 150 issues'}</p>}
    </section>
  );
}

export default function InspectPanel({ studio, zh, tab, setTab, selected, onInspect }) {
  const { scene, catalog } = studio;
  const tabs = {
    reading: zh ? '试读' : 'Read', inspect: zh ? '控件' : 'Inspect',
    notes: (zh ? '诊断' : 'Notes') + (scene.diagnostics.length ? ' · ' + scene.diagnostics.length : ''),
  };
  return (
    <aside className={styles.aside}>
      <div className={styles.tabs}>
        {Object.entries(tabs).map(([key, label]) =>
          <button type="button" key={key} aria-pressed={tab === key} onClick={() => setTab(key)}>{label}</button>)}
      </div>
      <div className={styles.sideBody}>
        <div hidden={tab !== 'reading'}><Reading studio={studio} zh={zh} /></div>
        {tab === 'inspect' && <Inspector box={selected ?? scene.root} catalog={catalog} zh={zh} />}
        {tab === 'notes' && <Notes scene={scene} zh={zh} onInspect={onInspect} />}
      </div>
    </aside>
  );
}
