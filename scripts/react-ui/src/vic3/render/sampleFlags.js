// Draw the small flag inside the same bounds used to measure the inline icon.
export function drawSampleFlag(ctx, country, x, y, width, height) {
  const [code, , motif, a, b, c] = country;
  function rect(fill, left, top, w, h) {
    ctx.fillStyle = fill;
    ctx.fillRect(left, top, w, h);
  }
  function cross(fill, size) {
    rect(fill, 12 - size / 2, 0, size, 20);
    rect(fill, 0, 10 - size / 2, 32, size);
  }
  function disk(fill, radius) {
    ctx.fillStyle = fill;
    ctx.beginPath();
    ctx.arc(16, 10, radius, 0, 2 * Math.PI);
    ctx.fill();
  }
  ctx.save();
  ctx.shadowColor = 'transparent';
  ctx.translate(x, y);
  ctx.scale(width / 32, height / 20);
  ctx.beginPath();
  ctx.rect(0, 0, 32, 20);
  ctx.clip();
  if (motif === 'v') {
    rect(a, 0, 0, 32, 20);
    rect(b, 11, 0, 11, 20);
    rect(c, 22, 0, 10, 20);
  } else if (motif === 'h') {
    rect(a, 0, 0, 32, 20);
    const offset = code === 'SPA' ? 5 : 6.7;
    rect(b, 0, offset, 32, 20 - offset * 2);
    rect(c, 0, 20 - offset, 32, offset);
    if (code === 'ARG') disk('#dda32c', 2);
  } else if (motif === 'cross') {
    rect(a, 0, 0, 32, 20);
    if (c) cross(c, 6);
    cross(b, c ? 3 : 4);
  } else if (motif === 'sun') {
    rect('#fff8e9', 0, 0, 32, 20);
    disk('#bd123b', 6);
  } else if (motif === 'plus') {
    rect('#d51c23', 0, 0, 32, 20);
    rect('#fff', 14, 3, 4, 14);
    rect('#fff', 9, 8, 14, 4);
  } else if (motif === 'stripes') {
    rect('#fff8e9', 0, 0, 32, 20);
    for (let i = 0; i < 13; i += 2) rect('#b32748', 0, i * 20 / 13, 32, 20 / 13);
    rect('#233e6e', 0, 0, 14, 11);
    for (let i = 0; i < 12; i++) rect('#fff', 2 + i % 4 * 3, 2 + Math.floor(i / 4) * 3, 1, 1);
  } else if (motif === 'diamond') {
    rect('#198341', 0, 0, 32, 20);
    ctx.fillStyle = '#f8cd3b';
    ctx.beginPath();
    ctx.moveTo(2, 10); ctx.lineTo(16, 2); ctx.lineTo(30, 10); ctx.lineTo(16, 18);
    ctx.fill();
    disk('#21478c', 4.5);
  } else if (motif === 'union') {
    rect('#193d75', 0, 0, 32, 20);
    for (const [color, size] of [['#fff', 4], ['#c4233e', 1.7]]) {
      ctx.strokeStyle = color;
      ctx.lineWidth = size;
      ctx.beginPath();
      ctx.moveTo(0, 0); ctx.lineTo(32, 20);
      ctx.moveTo(32, 0); ctx.lineTo(0, 20);
      ctx.stroke();
      rect(color, 0, 10 - size, 32, size * 2);
      rect(color, 16 - size, 0, size * 2, 20);
    }
  }
  ctx.strokeStyle = '#231e16aa';
  ctx.lineWidth = 1;
  ctx.strokeRect(0, 0, 32, 20);
  ctx.restore();
  return true;
}
