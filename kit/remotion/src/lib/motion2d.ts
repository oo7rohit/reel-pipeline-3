// Pure-function 2D & UI animation primitives for @speedy_devv-grade tactile motion.
// No clocks, no Math.random, no external state: every frame evaluates identically.

export const clamp01 = (x: number): number => (x < 0 ? 0 : x > 1 ? 1 : x);
export const lerp = (a: number, b: number, t: number): number => a + (b - a) * t;

export const easeOutCubic = (t: number): number => {
  const u = 1 - clamp01(t);
  return 1 - u * u * u;
};

export const easeInOutCubic = (t: number): number => {
  const x = clamp01(t);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
};

export const whip2d = (t: number): number => {
  const x = clamp01(t);
  return x < 0.5 ? 8 * x * x * x * x : 1 - Math.pow(-2 * x + 2, 4) / 2;
};

export function prog(fr: number, start: number, dur = 10, ease: (t: number) => number = easeOutCubic): number {
  return ease(clamp01((fr - start) / Math.max(1e-6, dur)));
}

// Closed-form damped spring (0 -> 1) without Remotion hook coupling so unit tests and pure helpers can share it.
export function spring2d(
  fr: number,
  start: number,
  opts: {freq?: number; damp?: number; fps?: number} = {},
): number {
  const frames = fr - start;
  if (frames <= 0) return 0;
  const freq = opts.freq ?? 2.6;
  const damp = Math.min(0.999, Math.max(0.05, opts.damp ?? 0.62));
  const fps = opts.fps ?? 30;
  const w = 2 * Math.PI * freq;
  const t = frames / fps;
  const wd = w * Math.sqrt(1 - damp * damp);
  return 1 - Math.exp(-damp * w * t) * (Math.cos(wd * t) + ((damp * w) / wd) * Math.sin(wd * t));
}

// Snappy UI card/chip entrance: crisp pop with controlled ~4-8% overshoot.
export const pop = (fr: number, start: number, damp = 0.62): number =>
  spring2d(fr, start, {freq: 3.1, damp});

// Kinetic slam scale: rapid approach + impact ring + settle.
export function slam2d(fr: number, start: number, dur = 6, overshoot = 0.08): number {
  if (fr < start) return 0;
  const t = (fr - start) / Math.max(1, dur);
  if (t < 1) return lerp(1.35, 1.0, easeOutCubic(t));
  const s = fr - start - dur;
  return 1 + overshoot * Math.exp(-s / 3.5) * Math.sin((2 * Math.PI * 3.8 * s) / 30);
}

// Wind-up anticipation before a quick push: dips negative before `start`, then accelerates to 1.
export function anticipate(fr: number, start: number, dur = 10, back = 0.1, anticDur = 4): number {
  if (fr <= start - anticDur) return 0;
  if (fr < start) {
    const u = (fr - (start - anticDur)) / anticDur;
    return -back * Math.sin((Math.PI * u) / 2);
  }
  return lerp(-back, 1, easeInOutCubic((fr - start) / Math.max(1, dur)));
}

// Deterministic pseudo-random float in [0, 1) from string or numbers.
export function hash01(seed: number, idx = 0): number {
  let h = Math.imul(seed | 0, 0x27d4eb2d) ^ Math.imul(idx | 0, 0x165667b1);
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

// Staggered item progress over `count` items.
export function stagger2d(
  fr: number,
  start: number,
  index: number,
  opts: {step?: number; dur?: number; damp?: number; spring?: boolean} = {},
): number {
  const s = start + index * (opts.step ?? 2);
  return opts.spring === false ? prog(fr, s, opts.dur ?? 10) : pop(fr, s, opts.damp ?? 0.65);
}

// Animated numeric counter landing cleanly on `target` at `start + dur`.
export function countUp(
  fr: number,
  start: number,
  dur: number,
  from: number,
  to: number,
  decimals = 0,
): string {
  const v = lerp(from, to, prog(fr, start, dur, easeOutCubic));
  return decimals > 0 ? v.toFixed(decimals) : Math.round(v).toLocaleString('en-US');
}

// Decaying rotational/positional recoil on impact frame `at`.
export function wobble2d(fr: number, at: number, amp = 6, decay = 4, freq = 5): number {
  const t = fr - at;
  if (t <= 0) return 0;
  return amp * Math.exp(-t / decay) * Math.sin((2 * Math.PI * freq * t) / 30);
}

export type Point2D = [number, number];

export function polylineLength(pts: readonly Point2D[]): number {
  if (pts.length < 2) return 0;
  let total = 0;
  for (let i = 1; i < pts.length; i++) {
    total += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  }
  return total;
}

export function pointOnPolyline(
  pts: readonly Point2D[],
  t: number,
): {x: number; y: number; angleDeg: number; totalLen: number} {
  if (pts.length === 0) return {x: 0, y: 0, angleDeg: 0, totalLen: 0};
  if (pts.length === 1) return {x: pts[0][0], y: pts[0][1], angleDeg: 0, totalLen: 0};
  const totalLen = polylineLength(pts);
  if (totalLen <= 1e-6) return {x: pts[0][0], y: pts[0][1], angleDeg: 0, totalLen: 0};
  const target = clamp01(t) * totalLen;
  let acc = 0;
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1];
    const [x1, y1] = pts[i];
    const segLen = Math.hypot(x1 - x0, y1 - y0);
    if (segLen <= 1e-6) continue;
    if (acc + segLen >= target || i === pts.length - 1) {
      const localT = clamp01((target - acc) / segLen);
      return {
        x: lerp(x0, x1, localT),
        y: lerp(y0, y1, localT),
        angleDeg: (Math.atan2(y1 - y0, x1 - x0) * 180) / Math.PI,
        totalLen,
      };
    }
    acc += segLen;
  }
  const last = pts[pts.length - 1];
  const prev = pts[pts.length - 2];
  return {
    x: last[0],
    y: last[1],
    angleDeg: (Math.atan2(last[1] - prev[1], last[0] - prev[0]) * 180) / Math.PI,
    totalLen,
  };
}

export function cubicPoint(
  p0: Point2D,
  p1: Point2D,
  p2: Point2D,
  p3: Point2D,
  t: number,
): {x: number; y: number; angleDeg: number} {
  const u = clamp01(t);
  const m = 1 - u;
  const b0 = m * m * m;
  const b1 = 3 * m * m * u;
  const b2 = 3 * m * u * u;
  const b3 = u * u * u;
  const x = b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0];
  const y = b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1];
  const dx = 3 * m * m * (p1[0] - p0[0]) + 6 * m * u * (p2[0] - p1[0]) + 3 * u * u * (p3[0] - p2[0]);
  const dy = 3 * m * m * (p1[1] - p0[1]) + 6 * m * u * (p2[1] - p1[1]) + 3 * u * u * (p3[1] - p2[1]);
  return {x, y, angleDeg: (Math.atan2(dy, dx) * 180) / Math.PI};
}

export function cubicLength(p0: Point2D, p1: Point2D, p2: Point2D, p3: Point2D, steps = 24): number {
  const n = Math.max(4, Math.round(steps));
  let total = 0;
  let prev = p0;
  for (let i = 1; i <= n; i++) {
    const pt = cubicPoint(p0, p1, p2, p3, i / n);
    total += Math.hypot(pt.x - prev[0], pt.y - prev[1]);
    prev = [pt.x, pt.y];
  }
  return total;
}

export function polylineToPath(pts: readonly Point2D[], cornerRadius = 0): string {
  if (pts.length === 0) return '';
  if (pts.length === 1) return `M ${pts[0][0].toFixed(2)} ${pts[0][1].toFixed(2)}`;
  if (cornerRadius <= 0 || pts.length === 2) {
    return pts
      .map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${p[0].toFixed(2)} ${p[1].toFixed(2)}`)
      .join(' ');
  }
  const cmds: string[] = [`M ${pts[0][0].toFixed(2)} ${pts[0][1].toFixed(2)}`];
  for (let i = 1; i < pts.length - 1; i++) {
    const [ax, ay] = pts[i - 1];
    const [bx, by] = pts[i];
    const [cx, cy] = pts[i + 1];
    const d1 = Math.hypot(bx - ax, by - ay);
    const d2 = Math.hypot(cx - bx, cy - by);
    if (d1 <= 1e-4 || d2 <= 1e-4) {
      cmds.push(`L ${bx.toFixed(2)} ${by.toFixed(2)}`);
      continue;
    }
    const r = Math.min(cornerRadius, d1 * 0.45, d2 * 0.45);
    const pInX = bx - ((bx - ax) / d1) * r;
    const pInY = by - ((by - ay) / d1) * r;
    const pOutX = bx + ((cx - bx) / d2) * r;
    const pOutY = by + ((cy - by) / d2) * r;
    cmds.push(`L ${pInX.toFixed(2)} ${pInY.toFixed(2)}`);
    cmds.push(`Q ${bx.toFixed(2)} ${by.toFixed(2)} ${pOutX.toFixed(2)} ${pOutY.toFixed(2)}`);
  }
  const last = pts[pts.length - 1];
  cmds.push(`L ${last[0].toFixed(2)} ${last[1].toFixed(2)}`);
  return cmds.join(' ');
}

export type DrawPathState = {
  progress: number;
  dasharray: string;
  dashoffset: number;
  pulseT: number | null;
  pulseOpacity: number;
};

// Pure SVG stroke reveal + traveling signal pulse state for `SignalPath` and `LeaderPin`.
export function drawPath(
  fr: number,
  start: number,
  dur: number,
  length: number,
  opts: {ease?: (t: number) => number; loopFrames?: number; pulse?: boolean} = {},
): DrawPathState {
  const safeLen = Math.max(1e-3, length);
  const ease = opts.ease ?? easeInOutCubic;
  const elapsed = fr - start;
  if (elapsed < 0) {
    return {progress: 0, dasharray: safeLen.toFixed(3), dashoffset: safeLen, pulseT: null, pulseOpacity: 0};
  }
  const progress = dur <= 0 ? 1 : prog(fr, start, dur, ease);
  const dashoffset = safeLen * (1 - progress);
  if (opts.pulse === false) {
    return {progress, dasharray: safeLen.toFixed(3), dashoffset, pulseT: null, pulseOpacity: 0};
  }
  const settledAt = start + Math.max(0, dur);
  if (fr < settledAt) {
    return {
      progress,
      dasharray: safeLen.toFixed(3),
      dashoffset,
      pulseT: progress,
      pulseOpacity: clamp01(progress * 4),
    };
  }
  const loopFrames = opts.loopFrames ?? 0;
  if (loopFrames > 0) {
    const cycle = ((fr - settledAt) % loopFrames) / loopFrames;
    return {
      progress: 1,
      dasharray: safeLen.toFixed(3),
      dashoffset: 0,
      pulseT: cycle,
      pulseOpacity: Math.sin(Math.PI * cycle),
    };
  }
  const tailFade = 1 - prog(fr, settledAt, 6, easeOutCubic);
  return {
    progress: 1,
    dasharray: safeLen.toFixed(3),
    dashoffset: 0,
    pulseT: tailFade > 0 ? 1 : null,
    pulseOpacity: tailFade,
  };
}
