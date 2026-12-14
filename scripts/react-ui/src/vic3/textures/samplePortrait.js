import { createSurface, releaseSurface } from './images.js';

export const silhouette = 'gfx/portraits/example_portraits/unknown.dds';

// Game placeholder portraits are tight headshots. Camera-body controls expect
// the head to occupy only the top of a figure. Keep the face proportional and
// use the game's generic uniform behind it, inside the original GUI mask.
export function portraitCamera(expression, inSlot) {
  const camera = String(expression).match(/'(camera_[\w]+)'/)?.[1];
  if (camera === 'camera_torso') return 'torso';
  if (/^camera_(?:body|event(?:_\w+)?)$/.test(camera)) return inSlot ? 'group' : 'body';
  return null;
}

export function portraitBounds(camera, width, height, ratio) {
  const [zoom, top] = { group: [1, 0.205], torso: [1.55, 0.18], body: [1.36, 0.1] }[camera];
  const base = Math.min(height * zoom, width * 1.9);
  const faceHeight = base * 0.335;
  const faceWidth = faceHeight * ratio;
  const x = width / 2;
  const y = height * top;
  return {
    face: [x - faceWidth / 2, y, faceWidth, faceHeight],
    coat: [x - base * 0.48, y - base * 0.2, base, base],
  };
}

function compose(camera, source, uniform, width, height) {
  const surface = createSurface();
  surface.width = width;
  surface.height = height;
  const context = surface.getContext('2d');
  const { face, coat } = portraitBounds(camera, width, height, source.width / source.height);
  context.drawImage(source, ...face);
  if (uniform) {
    // Feather the shoulder seam where the cropped portrait meets the torso.
    const fade = context.createLinearGradient(0, face[1] + face[3] * 0.81, 0, face[1] + face[3]);
    fade.addColorStop(0, 'white');
    fade.addColorStop(1, 'transparent');
    context.globalCompositeOperation = 'destination-in';
    context.fillStyle = fade;
    context.fillRect(0, 0, width, height);
    context.globalCompositeOperation = 'destination-over';
    context.drawImage(uniform, ...coat);
  }
  return surface;
}

export function createPortraitCache() {
  const cache = new Map();
  function frame(node, source, uniform, w, h) {
    const scale = Math.min(2, 512 / Math.max(w, h));
    const width = Math.max(1, Math.round(w * scale));
    const height = Math.max(1, Math.round(h * scale));
    const key = [node.props.texture, node.sampleCamera, width, height].join('|');
    if (!cache.has(key)) {
      if (cache.size >= 24) {
        const first = cache.keys().next().value;
        releaseSurface(cache.get(first));
        cache.delete(first);
      }
      cache.set(key, compose(node.sampleCamera, source, uniform, width, height));
    }
    return cache.get(key);
  }
  function clear() {
    for (const image of cache.values()) releaseSurface(image);
    cache.clear();
  }
  return { frame, clear };
}
