import React from 'react';
import styles from './studio.module.css';

export default function SampleRanking({ studio, zh }) {
  const { key, current, labels } = studio.scene.ranking;
  const choices = labels.slice().sort(([a], [b]) => a.localeCompare(b, 'en', { numeric: true }));
  function select(value) {
    const flags = new Map(studio.library.flags);
    flags.set(key, value);
    studio.library.update({ flags });
  }
  return <div className={styles.ranking}>
    <label>{zh ? '统计指标' : 'Statistic'}
      <select data-testid="ranking-metric" value={current} aria-label={zh ? '统计指标' : 'Statistic'}
        onChange={e => select(e.target.value)}>
        {choices.map(([id, label]) => <option key={id} value={id}>{id} · {label}</option>)}
      </select>
    </label>
    <p className={styles.note}>{zh
      ? '排名、数值和旗帜仅用于排版示意，未读取存档。关闭「用例值试读」可清空图表。'
      : 'Illustrative ranks, values and flags. No save data. Turn off sample values to clear the chart.'}</p>
  </div>;
}
