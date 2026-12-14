import React from 'react';
import styles from './studio.module.css';

// Only a set of boolean or literal comparisons is editable. Scripts and
// onclick handlers from the GUI are never evaluated.
export default function PreviewFlags({ studio, zh }) {
  const { choices, defaults, ranking } = studio.scene;
  const { flags = new Map(), update } = studio.library;
  if (!choices?.size && !flags.size) return null;
  const names = [...new Set([...choices.keys(), ...flags.keys()])].filter(key => key !== ranking?.key);
  if (!names.length) return null;
  function apply(event) {
    event.preventDefault();
    const next = new Map();
    if (ranking && flags.has(ranking.key)) next.set(ranking.key, flags.get(ranking.key));
    const values = new FormData(event.currentTarget);
    for (const [index, key] of names.entries()) {
      const chosen = values.get(String(index));
      if (chosen) next.set(key, chosen === 'present' ? true : chosen.slice(1));
    }
    update({ flags: next });
  }
  function display(key, value) {
    if (!zh || !choices.get(key)?.has('set') || !choices.get(key)?.has('unset')) return value;
    return value === 'set' ? '占用' : '空闲';
  }
  return <details className={styles.details}>
    <summary>{zh ? '预览界面条件' : 'Preview conditions'} · {names.filter(name => flags.has(name)).length} / {names.length}</summary>
    <p className={styles.note}>{zh
      ? '开关默认关闭。人物槽位可选占用或空闲，分页和数值使用标出的默认值。只影响当前预览，不执行游戏脚本。'
      : 'Flags start unset. Choose occupied or empty character slots, tabs and values for this preview. No scripts run.'}</p>
    <form onSubmit={apply} className={styles.flags}>
      {names.map((key, index) => {
        const choicesForKey = new Set(choices.get(key));
        const value = flags.get(key);
        if (typeof value === 'string') choicesForKey.add(value);
        return choicesForKey.size ? (
          <label key={key}>{key}
            <select name={index} aria-label={key} defaultValue={value === undefined ? '' : '=' + value}>
              <option value="">{defaults?.has(key) ? (zh ? '默认 · ' : 'Default · ') + display(key, defaults.get(key)) : (zh ? '未设置' : 'Unset')}</option>
              {[...choicesForKey].map(option => <option key={option} value={'=' + option}>{display(key, option)}</option>)}
            </select>
          </label>
        ) : <label key={key} className={styles.toggle}>
          <input name={index} type="checkbox" value="present" defaultChecked={!!value} />{key}
        </label>;
      })}
      <div className={styles.sourceButtons}>
        <button type="submit" className={styles.primary}>{zh ? '应用条件' : 'Apply conditions'}</button>
        <button type="button" onClick={event => {
          event.currentTarget.form.reset();
          update({ flags: undefined });
        }}>{zh ? '全部还原' : 'Reset all'}</button>
      </div>
    </form>
  </details>;
}
