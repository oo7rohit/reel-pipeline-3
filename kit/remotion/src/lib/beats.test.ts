import assert from 'node:assert/strict';
import {
  FPS,
  HANDLE,
  TOTAL_FRAMES,
  beatEnd,
  beatStart,
  captionChunksFromBeats,
  clipFrames,
  roundHalfUp,
  secToFrame,
  stepWindow,
  wordFrame,
  wordsOfBeat,
} from './beats.ts';
import {C, FONT, SAFE, SIZE} from './tokens.ts';

assert.equal(FPS, 30);
assert.equal(HANDLE, 15);
assert.equal(roundHalfUp(1.5), 2);
assert.equal(secToFrame(0.5), 15);

assert.equal(beatStart('b01'), 0);
assert.ok(beatEnd('b01') > beatStart('b01'));
assert.ok(TOTAL_FRAMES > beatEnd('b01'));

const words = wordsOfBeat('b01');
assert.ok(words.length >= 1, 'b01 must contain at least one word');
assert.equal(wordFrame('b01', words[0].w), words[0].frame);

const win = stepWindow('b01', 'b01');
assert.equal(win.from, beatStart('b01') - HANDLE);
assert.equal(win.durationInFrames, clipFrames(['b01']));

const derivedChunks = captionChunksFromBeats(['b01']);
assert.ok(derivedChunks.length >= 1 && derivedChunks[0].words.length >= 1);
assert.ok(derivedChunks.every((c) => c.from < c.to && c.text.length <= 28));

assert.ok(C.bg.startsWith('#') && C.accent.startsWith('#'));
assert.ok(SIZE.min >= 30 && SAFE.y0 < SAFE.y1 && FONT.headline >= 600);

console.log('beats & tokens selftest ok');
