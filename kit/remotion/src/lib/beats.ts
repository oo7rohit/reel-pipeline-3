import beatsData from './beats.json' with {type: 'json'};

export const FPS = 30;
export const HANDLE = 15;

export type WordTiming = {
  w: string;
  start: number;
  end: number;
  spoken?: string;
};

export type BeatEntry = {
  text: string;
  start: number;
  end: number;
  words: WordTiming[];
};

export type BeatsFile = {
  fps: number;
  total_s: number;
  gaps?: Array<{beat: string; after: string; inserted_at_s: number; seconds: number}>;
  beats: Record<string, BeatEntry>;
};

const DATA = beatsData as BeatsFile;

export const roundHalfUp = (x: number): number => Math.floor(x + 0.5);
export const secToFrame = (sec: number): number => roundHalfUp(sec * FPS);

const orderedBeatIds = Object.keys(DATA.beats).sort(
  (a, b) => DATA.beats[a].start - DATA.beats[b].start,
);

const LAST_BEAT = DATA.beats[orderedBeatIds[orderedBeatIds.length - 1]];
export const TOTAL_FRAMES = secToFrame(LAST_BEAT ? LAST_BEAT.end : DATA.total_s) + 18;

const norm = (s: string): string => s.toLowerCase().replace(/[^\w'\-%]/g, '');

export function beatStart(id: string): number {
  const b = DATA.beats[id];
  if (!b) throw new Error(`Unknown beat id: "${id}"`);
  return secToFrame(b.start);
}

export function beatEnd(id: string): number {
  const b = DATA.beats[id];
  if (!b) throw new Error(`Unknown beat id: "${id}"`);
  return secToFrame(b.end);
}

export function wordsOfBeat(beatId: string | string[]): Array<WordTiming & {frame: number; endFrame: number; beat: string}> {
  const ids = Array.isArray(beatId) ? beatId : [beatId];
  const out: Array<WordTiming & {frame: number; endFrame: number; beat: string}> = [];
  for (const id of ids) {
    const b = DATA.beats[id];
    if (!b) throw new Error(`Unknown beat id: "${id}"`);
    for (const w of b.words) {
      out.push({...w, frame: secToFrame(w.start), endFrame: secToFrame(w.end), beat: id});
    }
  }
  return out;
}

export function wordFrame(beatId: string | string[], phrase: string, n = 1): number {
  const ids = Array.isArray(beatId) ? beatId : [beatId];
  const words: WordTiming[] = [];
  for (const id of ids) {
    const b = DATA.beats[id];
    if (!b) throw new Error(`Unknown beat id: "${id}"`);
    words.push(...b.words);
  }
  const target = phrase.trim().split(/\s+/).map(norm).filter(Boolean);
  if (!target.length) throw new Error('wordFrame: empty phrase');
  const hits: number[] = [];
  for (let i = 0; i <= words.length - target.length; i++) {
    if (target.every((tok, j) => norm(words[i + j].w) === tok)) {
      hits.push(secToFrame(words[i].start));
    }
  }
  if (hits.length < n) {
    const avail = words.map((w) => w.w).join(' ');
    throw new Error(`wordFrame("${ids.join(',')}", "${phrase}", ${n}): only ${hits.length} hit(s) in [${avail}]`);
  }
  return hits[n - 1];
}

export function stepWindow(firstBeat: string, lastBeat: string): {from: number; durationInFrames: number} {
  const start = beatStart(firstBeat) - HANDLE;
  const end = beatEnd(lastBeat) + HANDLE;
  return {from: start, durationInFrames: Math.max(1, end - start)};
}

export function clipFrames(beats: string[]): number {
  if (!beats.length) throw new Error('clipFrames: empty beat list');
  return stepWindow(beats[0], beats[beats.length - 1]).durationInFrames;
}

export type DerivedCaptionWord = {
  text: string;
  from: number;
  to: number;
};

export type DerivedCaptionChunk = {
  text: string;
  from: number;
  to: number;
  beat: string;
  words: DerivedCaptionWord[];
};

export type CaptionChunkOptions = {
  maxChars?: number;
  maxWords?: number;
  /** Silence gap (frames) that forces a chunk split and clears the pill. */
  pauseGapFrames?: number;
  /** Frames to hold the pill after the last word before clearing into a pause. */
  tailFrames?: number;
};

/** Build 2-4 word sense-unit caption chunks directly from aligned beats.json word timings. */
export function captionChunksFromBeats(
  beatIds: string[] = orderedBeatIds,
  {maxChars = 24, maxWords = 4, pauseGapFrames = 12, tailFrames = 6}: CaptionChunkOptions = {},
): DerivedCaptionChunk[] {
  type WordItem = WordTiming & {frame: number; endFrame: number; beat: string};
  const allWords: WordItem[] = [];
  for (const id of beatIds) {
    allWords.push(...wordsOfBeat(id));
  }
  if (!allWords.length) return [];

  const groups: WordItem[][] = [];
  let cur: WordItem[] = [];
  const flush = () => {
    if (cur.length) {
      groups.push(cur);
      cur = [];
    }
  };

  for (let i = 0; i < allWords.length; i++) {
    const w = allWords[i];
    if (cur.length) {
      const prev = cur[cur.length - 1];
      const nextText = `${cur.map((x) => x.w).join(' ')} ${w.w}`;
      const gap = w.frame - prev.endFrame;
      const beatChanged = w.beat !== prev.beat;
      const prevPunct = /[.!?;:]$/.test(prev.w) || (/,$/ .test(prev.w) && cur.length >= 2);
      if (beatChanged || gap >= pauseGapFrames || prevPunct || cur.length >= maxWords || nextText.length > maxChars) {
        flush();
      }
    }
    cur.push(w);
  }
  flush();

  return groups.map((ws, idx) => {
    const next = groups[idx + 1];
    const from = ws[0].frame;
    const rawEnd = Math.max(from + 1, ws[ws.length - 1].endFrame);
    const sameBeatNext = next && next[0].beat === ws[0].beat;
    const gapToNext = next ? next[0].frame - rawEnd : pauseGapFrames;
    const to =
      next && (sameBeatNext || gapToNext < pauseGapFrames) && gapToNext < pauseGapFrames
        ? Math.max(rawEnd, next[0].frame)
        : Math.min(next ? next[0].frame : rawEnd + tailFrames, rawEnd + tailFrames);
    return {
      text: ws.map((w) => w.w).join(' '),
      from,
      to: Math.max(from + 1, to),
      beat: ws[0].beat,
      words: ws.map((w) => ({text: w.w, from: w.frame, to: Math.max(w.frame + 1, w.endFrame)})),
    };
  });
}
