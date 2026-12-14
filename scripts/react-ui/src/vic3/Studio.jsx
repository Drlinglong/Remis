import React, { useMemo, useRef, useState } from 'react';
import { IconFilePlus, IconFolderOpen, IconLanguage, IconLibraryPlus, IconRefresh, IconX } from '@tabler/icons-react';
import { useStudio } from './useStudio.js';
import { SampleEditor } from './reading/SampleText.jsx';
import PreviewCanvas from './PreviewCanvas.jsx';
import InspectPanel from './InspectPanel.jsx';
import DocumentReader from './reading/DocumentReader.jsx';
import styles from './studio.module.css';

const langNames = {
  simp_chinese: '简体中文', english: 'English', french: 'Français', german: 'Deutsch',
  spanish: 'Español', braz_por: 'Português', polish: 'Polski', japanese: '日本語',
  korean: '한국어', russian: 'Русский', turkish: 'Türkçe',
};

function OpenFolder({ library, slot, children }) {
  const input = useRef(null);
  function pick() {
    if (typeof window.showDirectoryPicker === 'function') library.add(slot, null, () => input.current?.click());
    else input.current.click();
  }
  return <>
    <button data-testid={'open-' + slot} type="button" disabled={library.busy} onClick={pick}
      className={slot === 'game' ? styles.primary : ''}>{children}</button>
    <input hidden type="file" webkitdirectory="" multiple ref={input} onChange={e => {
      if (e.target.files.length) library.add(slot, [...e.target.files]);
      e.target.value = '';
    }} />
  </>;
}

function Sources({ studio, zh }) {
  const { library, catalog } = studio;
  const { game, mod, translation, files } = catalog.input;
  const input = useRef(null);
  return (
    <>
      <header className={styles.header}>
        <div>
          <span className={styles.kicker}>REMIS &nbsp; / &nbsp; VICTORIA 3</span>
          <h1>{zh ? '界面预览与试读' : 'GUI & reading preview'}</h1>
        </div>
        <div className={styles.sourceButtons}>
          <OpenFolder library={library} slot="game"><IconFolderOpen />{zh ? '打开游戏目录' : 'Open game folder'}</OpenFolder>
          <OpenFolder library={library} slot="mod"><IconLibraryPlus />{zh ? '加载 Mod' : 'Load mod'}</OpenFolder>
          {(game || mod) && <OpenFolder library={library} slot="translation">
            <IconLanguage />{zh ? '叠加翻译包' : 'Add translation pack'}
          </OpenFolder>}
          <button type="button" disabled={library.busy} onClick={() => input.current.click()}><IconFilePlus />
            {zh ? '选择文件' : 'Open files'}
          </button>
          <input type="file" hidden multiple ref={input} data-testid="open-files" accept=".gui,.txt,.yml" onChange={e => {
            if (e.target.files.length) library.add('files', [...e.target.files]);
            e.target.value = '';
          }} />
        </div>
      </header>
      <div className={styles.sources}>
        {catalog.demo ? <span>{zh
          ? '当前是内置示例。可单独打开 .yml 试读或 .gui 看布局。也可选择 Victoria 3 或 game 目录，再叠加 Mod。'
          : 'Built-in example. Open a .yml to read or a .gui to preview a layout. You can also open Victoria 3 or game, then layer a mod over it.'}</span>
          : <>
            {!catalog.textOnly && <span>{game?.name || (zh ? '未加载原版' : 'No base game')}</span>}
            {[['mod', mod], ['translation', translation], ['files', files]].filter(([, s]) => s).map(([key, source]) =>
              <button type="button" key={key} onClick={() => library.remove(key)}>
                {key === 'translation' && (zh ? '译文 · ' : 'Translation · ')}{source.name} <IconX />
              </button>)}
            {!catalog.textOnly && <span>{catalog.definitions.size} GUI · {catalog.roots.length} {zh ? '个入口' : 'roots'}</span>}
            <button type="button" onClick={() => library.open(catalog.input, true)} disabled={library.busy}>
              <IconRefresh />{zh ? '重新读取' : 'Reload'}
            </button>
            <button type="button" onClick={() => library.open({})}>{zh ? '回到示例' : 'Example'}</button>
          </>}
        <span className={styles.spacer} />
        <span className={styles.local}>{zh ? '本机只读' : 'Local · read-only'}</span>
      </div>
    </>
  );
}

function RootSelect({ studio, zh }) {
  const { library, entry, catalog } = studio;
  const [query, setQuery] = useState('');
  const options = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const filtered = catalog.roots.filter(r => r === entry || (r.name + ' ' + r.file).toLowerCase().includes(needle));
    return filtered.map(r => (
      <option key={r.id} value={r.id}>
        {r.isType ? 'type · ' : ''}{r.name}  —  {r.file}:{r.line}
      </option>
    ));
  }, [catalog, entry, query]);
  return (
    <div className={styles.selector}>
      <label htmlFor="vic3-window">{zh ? '窗口或类型' : 'Window or type'}</label>
      <div className={styles.compound}>
        {catalog.roots.length > 12 && <input type="search" value={query} onChange={e => setQuery(e.target.value)}
          aria-label={zh ? '搜索名称或文件' : 'Filter by name or file'} placeholder={zh ? '筛选名称 / 文件' : 'Filter…'} />}
        <select id="vic3-window" data-testid="gui-root" value={entry.id} onChange={e => {
          library.update({ root: e.target.value, event: undefined, flags: undefined });
          setQuery('');
        }}>{options}</select>
      </div>
    </div>
  );
}

function Selectors({ studio, zh, browse }) {
  const { catalog, language, events, event, strings, library, viewport, setViewport } = studio;
  const eventOptions = useMemo(() => events.map(e => {
    const title = strings?.get(e.title);
    return <option value={e.id} key={e.id}>{title ? title.slice(0, 32) + ' · ' : ''}{e.id}</option>;
  }), [events, strings]);
  return (
    <div className={styles.selectors}>
      {!browse && <RootSelect studio={studio} zh={zh} key={catalog.definitions.size} />}
      {!browse && !!events.length && <label className={styles.selector}>
        {zh ? '事件' : 'Event'}
        <select data-testid="gui-event" value={event?.id ?? ''} onChange={e => library.update({ event: e.target.value })}>
          <option value="">{zh ? '仅显示窗口' : 'Window only'}</option>
          {eventOptions}
        </select>
      </label>}
      <label className={styles.selector}>
        {zh ? '文本语言' : 'Language'}
        <select data-testid="gui-language" value={language} onChange={e => library.update({ language: e.target.value })}>
          {[...new Set([...catalog.available, language])].map(lang =>
            <option key={lang} value={lang}>{langNames[lang] || lang}</option>)}
        </select>
      </label>
      {!browse && <label className={styles.selector}>
        {zh ? '参考分辨率' : 'Viewport'}
        <select value={viewport} onChange={e => setViewport(e.target.value)}>
          {['1280x720', '1920x1080', '2560x1440', '3840x2160'].map(size =>
            <option key={size} value={size}>{size.replace('x', ' × ')}</option>)}
        </select>
      </label>}
      {!catalog.demo && !catalog.textOnly && (browse || !!strings?.size) &&
        <div className={styles.sourceButtons}>
          <button type="button" onClick={() => library.update({ browsing: !browse })} aria-pressed={browse}>
            {browse ? (zh ? '返回窗口' : 'Back to window') : (zh ? '查阅词条' : 'Browse text')}
          </button>
        </div>}
    </div>
  );
}

function Media({ studio, zh }) {
  const { illustrative, setIllustrative, image, setImage, scene } = studio;
  const input = useRef(null);
  const video = scene.boxes.some(b => b.node.placeholder === 'video');
  if (!video && !scene.boxes.some(b => b.node.placeholder === 'portrait')) return null;
  return (
    <div className={styles.sources}>
      <label className={styles.toggle}><input type="checkbox" checked={illustrative}
        onChange={e => setIllustrative(e.target.checked)} />
        {zh ? '用游戏内的示例图代替视频和动态肖像' : 'Use game artwork for runtime video and portraits'}
      </label>
      {video && <>
        <button type="button" onClick={() => input.current.click()}>{zh ? '指定视频静帧' : 'Choose video still'}</button>
        <input ref={input} hidden type="file" accept=".dds,.png,.jpg,.jpeg,.webp"
          onChange={e => { if (e.target.files.length) setImage(e.target.files[0]); }} />
        {image && <button type="button" onClick={() => setImage(null)}>{image.name}<IconX /></button>}
      </>}
    </div>
  );
}

function Workarea({ studio, zh }) {
  const [tab, setTab] = useState('reading');
  const [selected, setSelected] = useState(null);
  const current = studio.scene.boxes.includes(selected) ? selected : null;
  function inspect(box) { setSelected(box); setTab('inspect'); }
  return <>
    <div className={styles.workarea}>
      <PreviewCanvas studio={studio} zh={zh} selected={current} onInspect={inspect} />
      <InspectPanel studio={studio} zh={zh} tab={tab} setTab={setTab} selected={current} onInspect={inspect} />
    </div>
    <Media studio={studio} zh={zh} />
  </>;
}

export default function Studio({ language = 'zh' }) {
  const zh = language.startsWith('zh');
  const studio = useStudio(zh);
  const browse = !!(studio.catalog.textOnly || studio.library.browsing);
  return (
    <main className={styles.studio}>
      <Sources studio={studio} zh={zh} />
      <Selectors studio={studio} zh={zh} browse={browse} />
      {studio.error && <div className={styles.warning} role="alert">
        {zh ? '读取失败，请检查目录和文件。' : 'Check the selected folders and files. '}{studio.error}
      </div>}
      {studio.busy && <div className={styles.loading} role="status">
        {zh ? '正在本机读取脚本、字体和贴图…' : 'Reading local scripts, fonts and textures…'}
      </div>}
      {!browse && studio.scene && !studio.library.busy && <Workarea studio={studio} zh={zh} />}
      {browse && studio.strings && !studio.library.busy &&
        <DocumentReader studio={studio} zh={zh} key={studio.language} />}
      <SampleEditor samples={studio.samples} zh={zh} />
    </main>
  );
}
