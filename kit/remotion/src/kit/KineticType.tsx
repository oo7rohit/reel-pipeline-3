// @speedy_devv-inspired word-by-word kinetic typography & tiered safe-zone captions.
import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {wordsOfBeat} from '../lib/beats';
import {pop, prog, slam2d} from '../lib/motion2d';
import {C, FONT, SAFE, SIZE} from '../lib/tokens';

export type KineticHookProps = {
  /** 0-based absolute voiceover frame (`vo`). */
  fr: number;
  /** Beat id(s) whose words build word-by-word in sync with speech. */
  beats: string | string[];
  /** Normalized lowercase words to accentuate with `accentColor` / pill highlight. */
  highlightWords?: string[];
  accentColor?: string;
  textColor?: string;
  fontSize?: number;
  /** Top Y offset inside UI-safe core (default 290, clear of top bar y < 220). */
  y?: number;
  maxWidth?: number;
  align?: 'center' | 'left';
  mode?: 'pop' | 'slam' | 'pill';
  /** Optional VO frame where the hook cleanly clears out. */
  untilFrame?: number;
};

const normWord = (w: string): string => w.toLowerCase().replace(/[^\w'\-%]/g, '');

export const KineticHook: React.FC<KineticHookProps> = ({
  fr,
  beats,
  highlightWords = [],
  accentColor = C.accent,
  textColor = C.text,
  fontSize = 92,
  y = 290,
  maxWidth = 880,
  align = 'center',
  mode = 'pop',
  untilFrame,
}) => {
  const words = useMemo(() => wordsOfBeat(beats), [beats]);
  const hiSet = useMemo(() => new Set(highlightWords.map(normWord)), [highlightWords]);
  const exitT = untilFrame !== undefined ? prog(fr, untilFrame - 8, 8) : 0;
  if (untilFrame !== undefined && fr >= untilFrame) return null;

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          top: y,
          left: align === 'center' ? (1080 - maxWidth) / 2 : SAFE.x0,
          width: maxWidth,
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: align === 'center' ? 'center' : 'flex-start',
          gap: '14px 18px',
          opacity: 1 - exitT,
          transform: `translateY(${-22 * exitT}px)`,
        }}
      >
        {words.map((w, i) => {
          const started = fr >= w.frame;
          if (!started && i > 0) return null;
          // Frame-0 readability rule: word 0 is visible immediately or pops cleanly on entry
          const p = mode === 'slam' ? slam2d(fr, w.frame, 5, 0.08) : pop(Math.max(fr, i === 0 ? w.frame + 4 : fr), w.frame, 0.58);
          const active = fr >= w.frame && fr <= w.endFrame + 2;
          const isHighlight = hiSet.has(normWord(w.w));
          const scale = mode === 'slam' ? (started ? p : 1) : 0.72 + 0.28 * p;
          const lift = mode === 'slam' ? 0 : (1 - p) * 20;
          const showPill = mode === 'pill' && active;
          return (
            <span
              key={`${w.beat}-${i}`}
              style={{
                display: 'inline-block',
                fontFamily: `${FONT.sans}, system-ui, sans-serif`,
                fontWeight: FONT.headline,
                fontSize,
                lineHeight: 1.06,
                letterSpacing: '-0.02em',
                color: showPill ? '#0B0F17' : isHighlight || active ? accentColor : textColor,
                backgroundColor: showPill ? accentColor : 'transparent',
                padding: showPill ? '4px 18px' : '2px 4px',
                borderRadius: 16,
                transform: `translateY(${lift.toFixed(2)}px) scale(${scale.toFixed(3)})`,
                textShadow: showPill ? 'none' : '0 8px 28px rgba(0,0,0,0.65)',
                opacity: i === 0 ? 1 : Math.min(1, p * 1.4),
              }}
            >
              {w.w}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

export type CaptionChunk = {
  text: string;
  from: number;
  to: number;
  beat?: string;
  accentWord?: string;
  words?: Array<{text: string; from: number; to: number}>;
};

export type TieredCaptionsProps = {
  fr: number;
  chunks: CaptionChunk[];
  /** Toggle off for captionless mute-test inspection renders. */
  enabled?: boolean;
  /** Beats where scene-integrated kinetic type already renders the narration. */
  hideBeats?: string[];
  fontSize?: number;
  color?: string;
  accentColor?: string;
  activeWordColor?: string;
  pillBg?: string;
};

export const TieredCaptions: React.FC<TieredCaptionsProps> = ({
  fr,
  chunks,
  enabled = true,
  hideBeats = [],
  fontSize = Math.max(SIZE.min, 56),
  color = C.text,
  accentColor = C.accent,
  activeWordColor,
  pillBg = 'rgba(10, 14, 22, 0.92)',
}) => {
  if (!enabled) return null;
  const hidden = new Set(hideBeats);
  const cur = chunks.find((c) => fr >= c.from && fr < c.to && (!c.beat || !hidden.has(c.beat)));
  if (!cur) return null;
  const p = pop(fr, cur.from, 0.66);
  const tokens = cur.words ? cur.words.map((w) => w.text) : cur.text.split(/\s+/);
  const targetAccent = cur.accentWord ? normWord(cur.accentWord) : null;

  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          top: SAFE.captionY0,
          left: SAFE.x0,
          width: SAFE.x1 - SAFE.x0, // keeps clear of right engagement rail x > 930
          height: SAFE.captionY1 - SAFE.captionY0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <div
          style={{
            backgroundColor: pillBg,
            border: '1px solid rgba(255, 255, 255, 0.14)',
            borderRadius: 20,
            padding: '12px 26px',
            boxShadow: '0 12px 32px rgba(0, 0, 0, 0.45)',
            transform: `translateY(${(1 - p) * 14}px) scale(${0.92 + 0.08 * p})`,
            opacity: Math.min(1, p * 1.6),
            textAlign: 'center',
          }}
        >
          <span
            style={{
              fontFamily: `${FONT.sans}, system-ui, sans-serif`,
              fontWeight: FONT.headline,
              fontSize,
              lineHeight: 1.15,
              color,
            }}
          >
            {tokens.map((tok, idx) => {
              const isAcc = targetAccent !== null && normWord(tok) === targetAccent;
              const w = cur.words?.[idx];
              const isActive = w !== undefined && fr >= w.from && fr <= w.to;
              const wordColor = isAcc ? accentColor : isActive && activeWordColor ? activeWordColor : color;
              return (
                <React.Fragment key={idx}>
                  {idx > 0 ? ' ' : ''}
                  <span style={{color: wordColor}}>{tok}</span>
                </React.Fragment>
              );
            })}
          </span>
        </div>
      </div>
    </AbsoluteFill>
  );
};
