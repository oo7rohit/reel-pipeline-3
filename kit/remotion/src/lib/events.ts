// Event registry linking exact visual frames to sound cues.
// Scenes export `EVENTS: SoundEvent[]` derived from their animation constants (`wordFrame`, `arrive(m)`).

export type SoundEvent = {
  /** Logical event id matching cue_sheet.yaml (e.g. "hook_slam", "chip_pop", "whip_zoom"). */
  id: string;
  /** Absolute voiceover frame (0-based at 30 fps) when visual contact or reveal occurs. */
  fr: number;
  /** Optional duration in frames for continuous sounds (risers, whooshes, servo whirs). */
  dur?: number;
  /** Human-readable description of the visual event. */
  what: string;
  /** Stereo pan hint from -1 (left) to +1 (right), default 0. */
  x?: number;
  /** Optional sound category hint ("hit" | "whoosh" | "ui" | "mech" | "riser" | "data"). */
  kind?: string;
};

export function eventAt(
  id: string,
  fr: number,
  what: string,
  opts: {dur?: number; x?: number; kind?: string} = {},
): SoundEvent {
  return {
    id,
    fr: Math.round(fr),
    what,
    ...(opts.dur !== undefined ? {dur: Math.round(opts.dur)} : {}),
    ...(opts.x !== undefined ? {x: Math.max(-1, Math.min(1, opts.x))} : {}),
    ...(opts.kind ? {kind: opts.kind} : {}),
  };
}

export function mergeEvents(...groups: SoundEvent[][]): SoundEvent[] {
  return groups.flat().sort((a, b) => a.fr - b.fr || a.id.localeCompare(b.id));
}
