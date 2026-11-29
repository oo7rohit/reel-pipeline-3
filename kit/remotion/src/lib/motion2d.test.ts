import assert from 'node:assert/strict';
import {
  anticipate,
  clamp01,
  countUp,
  cubicLength,
  cubicPoint,
  drawPath,
  hash01,
  lerp,
  pointOnPolyline,
  polylineLength,
  polylineToPath,
  pop,
  prog,
  slam2d,
  spring2d,
  stagger2d,
  whip2d,
  wobble2d,
  type Point2D,
} from './motion2d.ts';
import {eventAt, mergeEvents} from './events.ts';

// 1. Clamping and easing boundaries
assert.equal(clamp01(-0.5), 0);
assert.equal(clamp01(1.5), 1);
assert.equal(lerp(10, 20, 0.5), 15);
assert.equal(prog(5, 10, 10), 0);
assert.equal(prog(20, 10, 10), 1);
assert.ok(whip2d(0.5) === 0.5 && whip2d(0.1) < 0.05 && whip2d(0.9) > 0.95);

// 2. Damped springs and slams
assert.equal(spring2d(10, 10), 0);
let maxSpring = 0;
for (let f = 10; f <= 45; f += 0.5) maxSpring = Math.max(maxSpring, spring2d(f, 10, {freq: 3.1, damp: 0.55}));
assert.ok(maxSpring > 1.03 && maxSpring < 1.25, `expected spring overshoot, got ${maxSpring}`);
assert.ok(Math.abs(pop(100, 10) - 1) < 1e-4, 'pop settles to 1');

assert.equal(slam2d(9, 10), 0);
assert.ok(slam2d(11, 10) > 1.0, 'slam approaches from enlarged scale');
assert.ok(Math.abs(slam2d(100, 10) - 1) < 1e-4, 'slam settles to 1');

// 3. Anticipation dips negative before start, ends at 1
assert.equal(anticipate(5, 10, 10, 0.1, 4), 0);
assert.ok(anticipate(8, 10, 10, 0.1, 4) < 0, 'anticipate pulls back before start');
assert.equal(anticipate(20, 10, 10, 0.1, 4), 1);

// 4. Stagger, counters, hash determinism, wobble
assert.ok(stagger2d(14, 10, 0) > stagger2d(14, 10, 2), 'earlier index leads stagger');
assert.equal(countUp(10, 10, 10, 0, 1000), '0');
assert.equal(countUp(20, 10, 10, 0, 1000), '1,000');
assert.equal(hash01(42, 7), hash01(42, 7));
assert.equal(wobble2d(10, 10), 0);
assert.ok(Math.abs(wobble2d(12, 10)) > 0.5);

// 5. Signal path geometry & drawPath stroke/pulse state
const trace: Point2D[] = [
  [0, 0],
  [100, 0],
  [100, 100],
];
assert.equal(polylineLength([]), 0);
assert.equal(polylineLength([[10, 20]]), 0);
assert.equal(polylineLength(trace), 200);
const mid = pointOnPolyline(trace, 0.5);
assert.ok(Math.abs(mid.x - 100) < 1e-6 && Math.abs(mid.y - 0) < 1e-6);
const mid2 = pointOnPolyline(trace, 0.75);
assert.ok(Math.abs(mid2.x - 100) < 1e-6 && Math.abs(mid2.y - 50) < 1e-6 && Math.abs(mid2.angleDeg - 90) < 1e-6);
assert.equal(pointOnPolyline([], 0.5).totalLen, 0);

const rounded = polylineToPath(trace, 12);
assert.ok(rounded.startsWith('M 0.00 0.00') && rounded.includes('Q 100.00 0.00'));
const bezLen = cubicLength([0, 0], [0, 100], [100, 100], [100, 0]);
assert.ok(bezLen > 140 && bezLen < 240);
const bezMid = cubicPoint([0, 0], [0, 100], [100, 100], [100, 0], 0.5);
assert.ok(Math.abs(bezMid.x - 50) < 1e-6 && bezMid.y === 75);

const dpBefore = drawPath(9, 10, 20, 200);
assert.equal(dpBefore.progress, 0);
assert.equal(dpBefore.dashoffset, 200);
assert.equal(dpBefore.pulseT, null);

const dpMid = drawPath(20, 10, 20, 200, {loopFrames: 24});
assert.ok(dpMid.progress > 0.4 && dpMid.progress < 0.6);
assert.ok(Math.abs(dpMid.dashoffset - 200 * (1 - dpMid.progress)) < 1e-6);
assert.equal(dpMid.pulseT, dpMid.progress);
assert.ok(dpMid.pulseOpacity > 0.8);

const dpLoop = drawPath(42, 10, 20, 200, {loopFrames: 24});
assert.equal(dpLoop.progress, 1);
assert.equal(dpLoop.dashoffset, 0);
assert.ok(Math.abs((dpLoop.pulseT ?? 0) - 0.5) < 1e-6 && Math.abs(dpLoop.pulseOpacity - 1) < 1e-6);

const dpZero = drawPath(10, 10, 0, 0);
assert.equal(dpZero.progress, 1);
assert.equal(dpZero.dashoffset, 0);

// 6. Event sorting & clamping
const evs = mergeEvents(
  [eventAt('late', 45, 'second hit', {x: 2.0, kind: 'hit'})],
  [eventAt('early', 12.6, 'first hit', {x: -0.4, dur: 6.2})],
);
assert.equal(evs[0].id, 'early');
assert.equal(evs[0].fr, 13);
assert.equal(evs[0].dur, 6);
assert.equal(evs[1].x, 1);

console.log('motion2d & events selftest ok');
