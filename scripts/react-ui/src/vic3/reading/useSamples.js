import { useMemo, useState } from 'react';

const STORAGE_KEY = 'remis.vic3.reading.samples.v1';

function readSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    if (saved && typeof saved === 'object' && !Array.isArray(saved)) {
      return Object.fromEntries(Object.entries(saved).filter(([key, value]) =>
        /^[[$]/.test(key) && typeof value === 'string' && value.length <= 200));
    }
  } catch { /* Browsers can block storage for local files. */ }
  return {};
}

export function useSamples() {
  const [values, setValues] = useState(readSettings);
  const [editing, edit] = useState(null);
  const [temporary, setTemporary] = useState(false);

  function save(value) {
    const next = { ...values };
    if (value?.trim()) next[editing.key] = value;
    else delete next[editing.key];
    setValues(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      setTemporary(false);
    } catch { setTemporary(true); }
    edit(null);
  }

  return { values, edit, editing, save, temporary };
}

function columnStrings(rows) {
  const result = { source_value: new Map(), ai_value: new Map(), final_value: new Map() };
  for (const row of rows) {
    if (!row.key || row.row_type !== 'translation') continue;
    for (const field of Object.keys(result)) {
      if (typeof row[field] === 'string') result[field].set(row.key, row[field]);
    }
  }
  return result;
}

export function useReadingMode(available, language = 'en', targetPath = '', rows) {
  const [enabled, setEnabled] = useState(false);
  const active = available && enabled;
  const samples = useSamples();
  const strings = useMemo(() => active && rows ? columnStrings(rows) : {}, [active, rows]);
  const locale = String(targetPath).match(/(?:[/\\]|_l_)(simp_chinese|english)(?:[/\\]|\.yml$)/i)?.[1];
  return { available, active, setEnabled, language: locale || language, zh: language.startsWith('zh'), samples, strings };
}
