import React, { useEffect, useRef } from 'react';
import styles from './reading.module.css';

export function SampleEditor({ samples, zh }) {
  const ref = useRef(null);
  const part = samples.editing;
  useEffect(() => {
    if (part) ref.current?.showModal();
  }, [part]);

  if (!part) return null;
  return (
    <dialog ref={ref} className={styles.dialog} aria-labelledby="vic3-sample-title"
      onCancel={() => samples.edit(null)}>
      <form onSubmit={event => {
        event.preventDefault();
        samples.save(event.currentTarget.elements.valueText.value);
      }}>
        <h3 id="vic3-sample-title">{zh ? '自定义试读示例' : 'Edit sample value'}</h3>
        <code>{part.raw}</code>
        <label>{zh ? '试读时显示为' : 'Show in preview'}
          <input autoFocus name="valueText" autoComplete="off" maxLength={200}
            placeholder={part.auto ?? part.raw} defaultValue={part.text === part.raw ? '' : part.text} />
        </label>
        <p>{zh ? '本机的 Vic3 预览会共用这个表达式的例值。不会写入译文，也不会发送给模型。'
          : 'Shared by Vic3 previews on this device. Never saved to the translation or sent to a model.'}</p>
        <div className={styles.actions}>
          <button type="button" onClick={() => samples.save(null)}>{zh ? '还原默认' : 'Reset'}</button>
          <button type="button" onClick={() => samples.edit(null)}>{zh ? '取消' : 'Cancel'}</button>
          <button type="submit">{zh ? '应用' : 'Apply'}</button>
        </div>
      </form>
    </dialog>
  );
}

export function SampleText({ parts, edit, highlight, onHighlight, renderText }) {
  return (
    <span className={styles.text}>
      {parts.map((part, index) => {
        const content = part.raw && (part.custom || part.raw === part.text) ? part.text
          : part.text.replace(/\\n/g, '\n').replace(/#!|#[\w_+-]+(?:;[\w_+-]+)*[ \t]/g, '');
        const display = renderText ? renderText(content) : content;
        if (!part.raw) return <React.Fragment key={index}>{display}</React.Fragment>;
        return (
          <button key={index} type="button" className={styles.token}
            data-custom={part.custom} data-unknown={part.text === part.raw}
            data-matched={highlight === part.key}
            onMouseEnter={() => onHighlight?.(part.key)} onMouseLeave={() => onHighlight?.(null)}
            onFocus={() => onHighlight?.(part.key)} onBlur={() => onHighlight?.(null)}
            title={part.raw} onClick={() => edit(part)}>
            {display}
          </button>
        );
      })}
    </span>
  );
}
