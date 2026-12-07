/** Geometry for the monthly chart. Pure functions, so they're unit-tested (chartMath.test.ts). */

/** A round tick step (1, 2, 2.5 or 5 times a power of ten) giving about `ticks` gridlines. */
export function niceStep(range: number, ticks = 4) {
  const raw = range / ticks || 1;
  const pow = 10 ** Math.floor(Math.log10(raw));
  return ([1, 2, 2.5, 5, 10].find((m) => m * pow >= raw) ?? 10) * pow;
}

/** A column from the baseline with a 4px rounded data-end and a square base. */
export function columnPath(x: number, w: number, y0: number, y1: number) {
  const up = y1 < y0;
  const h = Math.abs(y0 - y1);
  if (h < 0.5) return "";
  const r = Math.min(4, h, w / 2);
  const end = up ? y1 + r : y1 - r;
  const tip = y1;
  return `M${x},${y0} V${end} Q${x},${tip} ${x + r},${tip} H${x + w - r} Q${x + w},${tip} ${x + w},${end} V${y0} Z`;
}
