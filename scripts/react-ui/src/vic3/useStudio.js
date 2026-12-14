import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { openCatalog, selectRoot } from './catalog.js';
import { demoCatalog } from './demo.js';
import { loadScene, measureScene } from './scene.js';
import { directorySource, fileSource } from './files/index.js';
import { useSamples } from './reading/useSamples.js';

function preferences(catalog, zh, previous) {
  const entry = selectRoot(catalog, previous?.root);
  const preferred = zh ? 'simp_chinese' : 'english';
  const pool = catalog.modLocales.length ? catalog.modLocales : catalog.available;
  const language = catalog.available.includes(previous?.language)
    ? previous.language : (pool.includes(preferred) ? preferred : pool[0]) || preferred;
  return { catalog, root: entry?.id, language, event: previous?.event,
    flags: previous?.root === entry?.id ? previous?.flags : undefined };
}

function useCatalog(zh) {
  const [selection, setSelection] = useState(() => preferences(demoCatalog(), zh));
  const [status, setStatus] = useState({});
  const pending = useRef();
  useEffect(() => () => pending.current?.abort(), []);

  const update = (next) => setSelection(s => ({ ...s, ...next }));
  async function open(input, keep = false) {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setStatus({ busy: true });
    try {
      const next = Object.values(input).some(Boolean) ? await openCatalog(input, controller.signal) : demoCatalog();
      if (controller.signal.aborted) return;
      setSelection(preferences(next, zh, keep ? selection : null));
      setStatus({});
    } catch (err) {
      if (!controller.signal.aborted) setStatus({ error: err.message });
    }
  }
  async function add(slot, files, fallback) {
    try {
      let handle;
      if (!files) {
        try { handle = await window.showDirectoryPicker({ mode: 'read' }); }
        catch (err) {
          if (fallback && ['NotSupportedError', 'SecurityError'].includes(err.name)) return fallback();
          throw err;
        }
      }
      const source = files ? fileSource(files) : await directorySource(handle);
      const current = selection.catalog.input;
      const input = slot === 'game' ? { game: source } : { ...current, [slot]: source };
      if (slot === 'mod') delete input.translation;
      await open(input, slot === 'translation' || (slot === 'files' && files.every(file => /\.yml$/i.test(file.name))));
    } catch (err) {
      if (err.name !== 'AbortError') setStatus({ error: err.message });
    }
  }
  function remove(slot) {
    const input = { ...selection.catalog.input, [slot]: null };
    if (slot === 'mod') delete input.translation;
    return open(input, slot === 'translation');
  }
  return { ...selection, ...status, open, update, add, remove };
}

function useStrings(catalog, language) {
  const [result, set] = useState({});
  useEffect(() => {
    const controller = new AbortController();
    catalog.localization(language, controller.signal)
      .then(strings => { if (!controller.signal.aborted) set({ catalog, language, strings }); })
      .catch(err => { if (!controller.signal.aborted) set({ catalog, language, error: err.message }); });
    return () => controller.abort();
  }, [catalog, language]);
  return result.catalog === catalog && result.language === language ? result : {};
}

function useScene(request) {
  const [result, set] = useState({});
  useEffect(() => {
    if (!request) return;
    let expired = false;
    let resource;
    loadScene(request).then(scene => {
      if (expired) scene.dispose();
      else {
        resource = scene;
        set({ request, scene });
      }
    }).catch(err => { if (!expired) set({ request, error: err.message }); });
    return () => { expired = true; resource?.dispose(); };
  }, [request]);
  return result.request === request ? result : {};
}

export function useStudio(zh) {
  const library = useCatalog(zh);
  const { catalog, language, flags } = library;
  const labels = useStrings(catalog, language);
  const entry = catalog.roots.find(r => r.id === library.root);
  const events = useMemo(() => catalog.events.filter(e => e.window === entry?.name), [catalog, entry]);
  const event = library.event === '' ? null : events.find(e => e.id === library.event) ?? events[0] ?? null;
  const [enabled, setEnabled] = useState(true);
  const [draft, setDraft] = useState('');
  const example = catalog.demo ? draft : '';
  const [illustrative, setIllustrative] = useState(true);
  const [image, setImage] = useState(null);
  const [viewport, setViewport] = useState('1920x1080');
  const samples = useSamples();
  const request = useMemo(() => labels.strings && entry && ({
    catalog, entry, event, language, strings: labels.strings, illustrative, image, flags,
  }), [catalog, entry, event, language, labels.strings, illustrative, image, flags]);
  const loaded = useScene(request);
  const measured = useMemo(() => {
    if (!loaded.scene) return {};
    try {
      const context = document.createElement('canvas').getContext('2d');
      if (!context) throw new Error('Canvas 2D is unavailable.');
      return { scene: measureScene(loaded.scene, {
        enabled, values: samples.values, viewport: viewport.split('x').map(Number), context, example,
      }) };
    } catch (err) { return { error: err.message }; }
  }, [loaded.scene, enabled, samples.values, viewport, example]);
  const clearImage = useCallback(() => setImage(null), []);
  useEffect(clearImage, [entry, event, clearImage]);
  const error = library.error || labels.error || loaded.error || measured.error;
  const ready = catalog.textOnly ? labels.strings : measured.scene;
  return {
    library, catalog, language, entry, event, events, strings: labels.strings, scene: measured.scene,
    error, busy: library.busy || (!ready && !error), viewport, setViewport,
    samples, enabled, setEnabled, illustrative, setIllustrative, image, setImage, draft, setDraft,
  };
}
