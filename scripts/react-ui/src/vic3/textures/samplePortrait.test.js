import { describe, expect, it } from 'vitest';
import { portraitCamera, portraitBounds } from './samplePortrait.js';

describe('sample portrait framing', () => {
  it('chooses framing from the declared camera and whether the character has a slot', () => {
    const camera = "[Character.GetAnimatedPortrait('environment', 'camera_body', 'idle', Size)]";
    expect(portraitCamera(camera, true)).toBe('group');
    expect(portraitCamera(camera, false)).toBe('body');
    expect(portraitCamera("'camera_event_left'", true)).toBe('group');
    expect(portraitCamera("'camera_torso'", false)).toBe('torso');
    expect(portraitCamera("'camera_head'", false)).toBeNull();
    expect(portraitCamera(undefined, false)).toBeNull();
  });

  it('keeps all five faces inside separate slots, above labels and at natural aspect ratio', () => {
    const slots = [[-62, 305, 265], [30, 285, 280], [130, 265, 300], [250, 285, 280], [358, 305, 265]];
    let previous = 0;
    for (const [left, top, size] of slots) {
      const { face: [x, y, w, h] } = portraitBounds('group', size, size, 283 / 314);
      expect(x + left).toBeGreaterThan(previous);
      expect(y + top).toBeGreaterThan(285);
      expect(y + top + h).toBeLessThan(450);
      expect(w / h).toBeCloseTo(283 / 314);
      previous = left + x + w;
    }
    expect(previous).toBeLessThan(560);
    const { face } = portraitBounds('torso', 184, 222, 283 / 314);
    expect(face[1]).toBeGreaterThan(30);
    expect(face[3]).toBeLessThan(120);
  });
});
