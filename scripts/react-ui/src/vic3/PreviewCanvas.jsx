import React, { useLayoutEffect, useRef, useState } from 'react';
import { IconFocusCentered, IconMinus, IconPlus } from '@tabler/icons-react';
import { paintGui, pick } from './render/paint.js';
import styles from './studio.module.css';

function points(event, canvas, scene) {
  const rect = canvas.getBoundingClientRect();
  return [(event.clientX - rect.left) * scene.root.w / rect.width,
    (event.clientY - rect.top) * scene.root.h / rect.height];
}

function useFit(container, root) {
  const [fit, setFit] = useState(1);
  useLayoutEffect(() => {
    const panel = container.current;
    const resize = () => setFit(Math.max(0.04, Math.min(1, (panel.clientWidth - 40) / root.w,
      (panel.clientHeight - 40) / root.h)));
    const observer = new ResizeObserver(resize);
    observer.observe(panel);
    resize();
    return () => observer.disconnect();
  }, [container, root]);
  return fit;
}

function useCanvas(scene) {
  const ref = useRef(null);
  const [drawing, setDrawing] = useState({ hits: [] });
  useLayoutEffect(() => {
    const canvas = ref.current;
    const scrolls = new Map();
    let painted;
    function paint() {
      try { painted = paintGui(canvas, scene, scrolls); }
      catch (err) { painted = { hits: [], error: err.message }; }
      setDrawing(painted);
    }
    function wheel(event) {
      if (event.ctrlKey || event.shiftKey) return;
      const area = pick(painted.hits, ...points(event, canvas, scene))?.scroller;
      if (!area) return;
      const before = scrolls.get(area) || 0;
      const delta = event.deltaY * (event.deltaMode === 1 ? 18 : 1);
      const next = Math.max(0, Math.min(area.scrollMax, before + delta));
      if (next === before) return;
      event.preventDefault();
      scrolls.set(area, next);
      paint();
    }
    paint();
    canvas.addEventListener('wheel', wheel, { passive: false });
    return () => canvas.removeEventListener('wheel', wheel);
  }, [scene]);
  return { ref, drawing };
}

export default function PreviewCanvas({ studio, zh, selected, onInspect }) {
  const { scene, entry, event, language, catalog } = studio;
  const { root } = scene;
  const panel = useRef(null);
  const [zoom, setZoom] = useState(null);
  const [hover, setHover] = useState(null);
  const { ref, drawing } = useCanvas(scene);
  const fit = useFit(panel, root);
  const scale = zoom ?? fit;
  const adjust = step => setZoom(Math.max(0.1, Math.min(3, scale + step)));
  const hit = drawing.hits.find(h => h.box === (hover ?? selected));
  function find(event) { return pick(drawing.hits, ...points(event, ref.current, scene))?.box; }
  return (
    <section className={styles.canvasPane}>
      <div className={styles.canvasTools}>
        <span className={styles.size}>{Math.round(root.w)} × {Math.round(root.h)}</span>
        {scene.ranking && studio.enabled && <span className={styles.sampleBadge}>
          {zh ? '示例数据' : 'Sample data'} · {scene.ranking.rows.length} {zh ? '个国家' : 'countries'}
        </span>}
        <span className={styles.spacer} />
        <button type="button" aria-label={zh ? '缩小' : 'Zoom out'} onClick={() => adjust(-0.1)}><IconMinus /></button>
        <button type="button" title="100%" onClick={() => setZoom(1)}>{Math.round(scale * 100)}%</button>
        <button type="button" aria-label={zh ? '放大' : 'Zoom in'} onClick={() => adjust(0.1)}><IconPlus /></button>
        <button type="button" onClick={() => setZoom(null)}><IconFocusCentered />{zh ? '适应' : 'Fit'}</button>
      </div>
      <div className={styles.viewport} ref={panel}>
        <div className={styles.paper} data-demo={!!catalog.demo} style={{ width: root.w * scale, height: root.h * scale }}>
          <canvas ref={ref} data-testid="gui-canvas" data-window={entry.name} data-event={event?.id ?? ''}
            data-language={language} aria-label={entry.name}
            onMouseMove={e => setHover(find(e))} onMouseLeave={() => setHover(null)}
            onClick={e => { const box = find(e); if (box) onInspect(box); }} />
          {hit && <div className={styles.bounds} style={{
            left: hit.x * scale, top: hit.y * scale, width: hit.w * scale, height: hit.h * scale,
          }} />}
        </div>
      </div>
      <div className={styles.status} role="status">
        {drawing.error || (drawing.limited && (zh ? '绘制达到资源上限' : 'Painting budget reached')) ||
          (hit ? [hit.box.node.name || hit.box.node.type, hit.box.node.file + ':' + hit.box.node.line,
            Math.round(hit.box.w) + ' × ' + Math.round(hit.box.h)].join('  ·  ')
            : (zh ? '点击控件查看定义，滚轮可浏览窗口内的滚动区' : 'Select a widget to inspect it. Use the wheel inside scroll areas.'))}
      </div>
    </section>
  );
}
