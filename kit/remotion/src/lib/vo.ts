import {useCurrentFrame} from 'remotion';

/**
 * Convert the local frame inside a <Sequence from={win.from}> (or standalone preview)
 * into the shared 0-based absolute voiceover frame (`vo`).
 */
export function useVoFrame(win: {from: number}): number {
  return useCurrentFrame() + win.from;
}
