import React from 'react';
import { inlineIcon, TEXT_ICON } from './render/textIcons.js';

// Reuse the canvas preview's loaded textures. Keep the source token readable
// when an icon is unavailable, including when running without a game folder.
export function inlineIcons(icons, textures) {
  if (!icons?.size) return undefined;
  let remaining = 32;
  return text => {
    if (!text.includes('@')) return text;
    const pieces = [];
    let start = 0;
    for (const match of text.matchAll(TEXT_ICON)) {
      if (!remaining) break;
      const icon = inlineIcon(icons.get(match[1].toLowerCase()), 16);
      if (!icon) continue;
      const { width, height, node } = icon;
      pieces.push(text.slice(start, match.index));
      pieces.push(<canvas key={match.index} width={Math.ceil(width * 2)} height={Math.ceil(height * 2)}
        role="img" aria-label={node.flagTitle || match[0]} title={node.flagTitle || match[0]}
        style={{ width, height, verticalAlign: 'middle' }}
        ref={canvas => {
          if (canvas) textures.draw(canvas.getContext('2d'), node, 0, 0, canvas.width, canvas.height);
        }} />);
      remaining--;
      start = match.index + match[0].length;
    }
    return start ? [...pieces, text.slice(start)] : text;
  };
}
