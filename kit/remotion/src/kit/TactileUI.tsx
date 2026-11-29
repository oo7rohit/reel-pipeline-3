// @speedy_devv-inspired tactile UI, hardware bezel, studio backdrop, callout pin, and signal-path primitives.
// Pure deterministic functions of `fr`: zero Math.random(), zero Date, zero mutable clocks.
import React, {useId, useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {
  clamp01,
  cubicLength,
  cubicPoint,
  drawPath,
  pointOnPolyline,
  polylineLength,
  polylineToPath,
  pop,
  prog,
  type Point2D,
} from '../lib/motion2d';
import {C, FONT, SIZE} from '../lib/tokens';

export {drawPath, polylineToPath, pointOnPolyline, cubicPoint, type Point2D};

const tok = (key: string, fallback: string): string => (C as Record<string, string>)[key] ?? fallback;

const withAlpha = (hex: string, alpha: number): string => {
  const clean = hex.trim().replace('#', '');
  if (clean.length === 3) {
    const r = parseInt(clean[0] + clean[0], 16);
    const g = parseInt(clean[1] + clean[1], 16);
    const b = parseInt(clean[2] + clean[2], 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }
  if (clean.length >= 6) {
    const r = parseInt(clean.slice(0, 2), 16);
    const g = parseInt(clean.slice(2, 4), 16);
    const b = parseInt(clean.slice(4, 6), 16);
    if (Number.isFinite(r) && Number.isFinite(g) && Number.isFinite(b)) {
      return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }
  }
  return hex;
};

export type StudioBackdropProps = {
  /** 0-based frame driving subtle ambient studio light breathing. */
  fr?: number;
  bg?: string;
  fog?: string;
  glowColor?: string;
  secondaryGlow?: string;
  gridStyle?: 'dots' | 'blueprint' | 'none';
  gridSpacing?: number;
  glowY?: number;
  gridOpacity?: number;
  children?: React.ReactNode;
};

export const StudioBackdrop: React.FC<StudioBackdropProps> = ({
  fr = 0,
  bg = tok('bg', '#0C1018'),
  fog = tok('bg_fog', '#131D2E'),
  glowColor = tok('accent_2', tok('accent', '#22D3EE')),
  secondaryGlow = tok('accent', '#FF9F1C'),
  gridStyle = 'dots',
  gridSpacing = 48,
  glowY = 0.36,
  gridOpacity = 0.42,
  children,
}) => {
  const rawId = useId();
  const patId = `studio_grid_${rawId.replace(/[^a-zA-Z0-9_-]/g, '_')}`;
  const maskId = `studio_mask_${rawId.replace(/[^a-zA-Z0-9_-]/g, '_')}`;
  const lineCol = tok('line', '#2E3C54');

  const driftX = Math.sin(fr * 0.025) * 32;
  const driftY = Math.cos(fr * 0.019) * 18;
  const keyAlpha = 0.16 + Math.sin(fr * 0.04) * 0.025;
  const lowerAlpha = 0.12 + Math.cos(fr * 0.032) * 0.02;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: bg,
        backgroundImage: [
          `radial-gradient(ellipse 76% 42% at ${(50 + driftX * 0.04).toFixed(2)}% ${(glowY * 100 + driftY * 0.03).toFixed(2)}%, ${withAlpha(glowColor, keyAlpha)} 0%, ${withAlpha(glowColor, 0)} 74%)`,
          `radial-gradient(ellipse 84% 44% at ${(50 - driftX * 0.03).toFixed(2)}% 84%, ${withAlpha(secondaryGlow, lowerAlpha)} 0%, ${withAlpha(secondaryGlow, 0)} 76%)`,
          `linear-gradient(180deg, ${bg} 0%, ${fog} 54%, ${bg} 100%)`,
        ].join(', '),
      }}
    >
      {gridStyle !== 'none' && (
        <svg
          width={1080}
          height={1920}
          viewBox="0 0 1080 1920"
          style={{position: 'absolute', inset: 0, pointerEvents: 'none', opacity: gridOpacity}}
        >
          <defs>
            <pattern id={patId} width={gridSpacing} height={gridSpacing} patternUnits="userSpaceOnUse">
              {gridStyle === 'dots' ? (
                <>
                  <circle cx={gridSpacing / 2} cy={gridSpacing / 2} r={1.8} fill={lineCol} opacity={0.95} />
                  <circle cx={0} cy={0} r={1.2} fill={glowColor} opacity={0.35} />
                </>
              ) : (
                <>
                  <path
                    d={`M ${gridSpacing} 0 L 0 0 0 ${gridSpacing}`}
                    fill="none"
                    stroke={lineCol}
                    strokeWidth={1.2}
                    opacity={0.75}
                  />
                  <circle cx={0} cy={0} r={2} fill={glowColor} opacity={0.4} />
                </>
              )}
            </pattern>
            <radialGradient id={maskId} cx="50%" cy="44%" r="65%">
              <stop offset="0%" stopColor="#FFFFFF" stopOpacity="1" />
              <stop offset="72%" stopColor="#FFFFFF" stopOpacity="0.65" />
              <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.18" />
            </radialGradient>
            <mask id={`${maskId}_m`}>
              <rect width={1080} height={1920} fill={`url(#${maskId})`} />
            </mask>
          </defs>
          <rect width={1080} height={1920} fill={`url(#${patId})`} mask={`url(#${maskId}_m)`} />
        </svg>
      )}
      {/* Soft edge vignette */}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background:
            'radial-gradient(ellipse 84% 72% at 50% 48%, rgba(0,0,0,0) 54%, rgba(4,7,12,0.52) 100%)',
        }}
      />
      {children}
    </AbsoluteFill>
  );
};

export type GlassCardProps = {
  fr: number;
  /** Frame when card pops in. Default -8 makes card already settled at fr=0. */
  enterAt?: number;
  exitAt?: number;
  x?: number;
  y?: number;
  width?: number | string;
  height?: number | string;
  padding?: number | string;
  radius?: number;
  accentColor?: string;
  surface?: string;
  blur?: number;
  tiltDeg?: number;
  style?: React.CSSProperties;
  children?: React.ReactNode;
};

export const GlassCard: React.FC<GlassCardProps> = ({
  fr,
  enterAt = -8,
  exitAt,
  x,
  y,
  width,
  height,
  padding = 24,
  radius = 24,
  accentColor,
  surface = withAlpha(tok('surface', '#172030'), 0.78),
  blur = 18,
  tiltDeg = 0,
  style,
  children,
}) => {
  if (fr < enterAt) return null;
  if (exitAt !== undefined && fr >= exitAt) return null;
  const enterP = pop(fr, enterAt, 0.62);
  const exitP = exitAt !== undefined ? prog(fr, exitAt - 8, 8) : 0;
  const vis = Math.min(1, enterP * 1.45) * (1 - exitP);
  const scale = (0.9 + 0.1 * enterP) * (1 - 0.05 * exitP);
  const liftY = (1 - enterP) * 26 - exitP * 18;
  const borderCol = accentColor ? withAlpha(accentColor, 0.42) : 'rgba(255, 255, 255, 0.16)';

  const posStyle: React.CSSProperties =
    x !== undefined || y !== undefined
      ? {position: 'absolute', left: x ?? 0, top: y ?? 0}
      : {position: 'relative'};

  return (
    <div
      style={{
        ...posStyle,
        width,
        height,
        padding,
        borderRadius: radius,
        backgroundColor: surface,
        backgroundImage: accentColor
          ? `linear-gradient(160deg, ${withAlpha(accentColor, 0.14)} 0%, rgba(255,255,255,0.03) 44%, rgba(0,0,0,0.08) 100%)`
          : 'linear-gradient(160deg, rgba(255,255,255,0.09) 0%, rgba(255,255,255,0.015) 48%, rgba(0,0,0,0.1) 100%)',
        border: `1.5px solid ${borderCol}`,
        backdropFilter: `blur(${blur}px)`,
        WebkitBackdropFilter: `blur(${blur}px)`,
        boxShadow: [
          '0 22px 54px rgba(0, 0, 0, 0.52)',
          'inset 0 1px 0 rgba(255, 255, 255, 0.24)',
          ...(accentColor ? [`0 0 36px ${withAlpha(accentColor, 0.16)}`] : []),
        ].join(', '),
        opacity: clamp01(vis),
        transform: `translateY(${liftY.toFixed(2)}px) rotate(${tiltDeg}deg) scale(${scale.toFixed(4)})`,
        boxSizing: 'border-box',
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export type DeviceFrameProps = {
  fr: number;
  enterAt?: number;
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  variant?: 'phone' | 'tablet' | 'module';
  bezelColor?: string;
  screenBg?: string;
  glowColor?: string;
  glowStrength?: number;
  /** 0..1 peels screen glass toward translucent X-ray hardware grid. */
  xrayProgress?: number;
  island?: boolean;
  tiltDeg?: number;
  style?: React.CSSProperties;
  children?: React.ReactNode;
};

export const DeviceFrame: React.FC<DeviceFrameProps> = ({
  fr,
  enterAt = -8,
  x,
  y,
  width = 460,
  height = 920,
  variant = 'phone',
  bezelColor = tok('surface_hi', '#202B3D'),
  screenBg = tok('bg', '#0B101A'),
  glowColor = tok('accent_2', tok('accent', '#22D3EE')),
  glowStrength = 0.26,
  xrayProgress = 0,
  island = variant === 'phone',
  tiltDeg = 0,
  style,
  children,
}) => {
  if (fr < enterAt) return null;
  const p = pop(fr, enterAt, 0.64);
  const scale = 0.91 + 0.09 * p;
  const liftY = (1 - p) * 34;
  const outerR = variant === 'phone' ? 56 : variant === 'tablet' ? 38 : 26;
  const bezelPad = variant === 'phone' ? 14 : variant === 'tablet' ? 18 : 12;
  const innerR = Math.max(12, outerR - bezelPad);
  const xray = clamp01(xrayProgress);
  const sheenShift = ((fr * 2.4) % 240) - 80;

  const posStyle: React.CSSProperties =
    x !== undefined || y !== undefined
      ? {position: 'absolute', left: x ?? 0, top: y ?? 0}
      : {position: 'relative'};

  return (
    <div
      style={{
        ...posStyle,
        width,
        height,
        borderRadius: outerR,
        padding: bezelPad,
        background: `linear-gradient(145deg, ${bezelColor} 0%, #101622 52%, #192232 100%)`,
        border: '1.5px solid rgba(255, 255, 255, 0.22)',
        boxShadow: [
          `0 28px 72px rgba(0, 0, 0, 0.62)`,
          `0 0 64px ${withAlpha(glowColor, glowStrength)}`,
          `inset 0 1.5px 1px rgba(255, 255, 255, 0.28)`,
          `inset 0 -2px 4px rgba(0, 0, 0, 0.5)`,
        ].join(', '),
        opacity: clamp01(p * 1.5),
        transform: `translateY(${liftY.toFixed(2)}px) rotate(${tiltDeg}deg) scale(${scale.toFixed(4)})`,
        boxSizing: 'border-box',
        ...style,
      }}
    >
      {/* Side hardware buttons for authentic phone/tablet silhouette */}
      {variant !== 'module' && (
        <>
          <div
            style={{
              position: 'absolute',
              left: -5,
              top: Math.round(height * 0.2),
              width: 5,
              height: 54,
              borderRadius: '4px 0 0 4px',
              backgroundColor: 'rgba(255,255,255,0.22)',
            }}
          />
          <div
            style={{
              position: 'absolute',
              left: -5,
              top: Math.round(height * 0.29),
              width: 5,
              height: 54,
              borderRadius: '4px 0 0 4px',
              backgroundColor: 'rgba(255,255,255,0.22)',
            }}
          />
          <div
            style={{
              position: 'absolute',
              right: -5,
              top: Math.round(height * 0.25),
              width: 5,
              height: 82,
              borderRadius: '0 4px 4px 0',
              backgroundColor: 'rgba(255,255,255,0.25)',
            }}
          />
        </>
      )}

      {/* Inner screen / chassis window */}
      <div
        style={{
          position: 'relative',
          width: '100%',
          height: '100%',
          borderRadius: innerR,
          overflow: 'hidden',
          backgroundColor: screenBg,
          boxShadow: 'inset 0 0 0 1px rgba(255,255,255,0.1)',
        }}
      >
        {/* Optional X-ray internal copper/cyan trace grid revealed as xrayProgress rises */}
        {xray > 0.01 && (
          <div
            style={{
              position: 'absolute',
              inset: 0,
              opacity: xray * 0.65,
              backgroundImage: [
                `repeating-linear-gradient(0deg, ${withAlpha(glowColor, 0.26)} 0 1px, transparent 1px 28px)`,
                `repeating-linear-gradient(90deg, ${withAlpha(glowColor, 0.26)} 0 1px, transparent 1px 28px)`,
              ].join(', '),
              pointerEvents: 'none',
            }}
          />
        )}

        <div style={{position: 'relative', width: '100%', height: '100%', opacity: 1 - xray * 0.35}}>
          {children}
        </div>

        {/* Dynamic Island pill */}
        {island && (
          <div
            style={{
              position: 'absolute',
              top: 14,
              left: '50%',
              transform: 'translateX(-50%)',
              width: Math.round(width * 0.26),
              height: 26,
              borderRadius: 999,
              backgroundColor: '#05070B',
              border: '1px solid rgba(255,255,255,0.1)',
              boxShadow: '0 2px 8px rgba(0,0,0,0.6)',
              pointerEvents: 'none',
            }}
          />
        )}

        {/* Diagonal glass specular sheen */}
        <div
          style={{
            position: 'absolute',
            inset: '-25%',
            background: `linear-gradient(112deg, transparent ${38 + sheenShift * 0.06}%, rgba(255,255,255,0.065) ${48 + sheenShift * 0.06}%, transparent ${58 + sheenShift * 0.06}%)`,
            pointerEvents: 'none',
          }}
        />
      </div>
    </div>
  );
};

export type SignalPathProps = {
  fr: number;
  start?: number;
  dur?: number;
  pts?: readonly Point2D[];
  cornerRadius?: number;
  bezier?: [Point2D, Point2D, Point2D, Point2D];
  color?: string;
  strokeWidth?: number;
  glow?: number;
  /** Loop cycle in frames for traveling signal pulse after draw completes (0 = one-shot). */
  loopPulseFrames?: number;
  pulseRadius?: number;
  trackOpacity?: number;
};

export const SignalPath: React.FC<SignalPathProps> = ({
  fr,
  start = 0,
  dur = 18,
  pts,
  cornerRadius = 16,
  bezier,
  color = tok('accent_2', tok('accent', '#22D3EE')),
  strokeWidth = 5,
  glow = 0.45,
  loopPulseFrames = 28,
  pulseRadius = 8,
  trackOpacity = 0.18,
}) => {
  const geom = useMemo(() => {
    if (bezier) {
      const [p0, p1, p2, p3] = bezier;
      return {
        d: `M ${p0[0].toFixed(2)} ${p0[1].toFixed(2)} C ${p1[0].toFixed(2)} ${p1[1].toFixed(2)}, ${p2[0].toFixed(2)} ${p2[1].toFixed(2)}, ${p3[0].toFixed(2)} ${p3[1].toFixed(2)}`,
        len: cubicLength(p0, p1, p2, p3),
        sample: (t: number) => cubicPoint(p0, p1, p2, p3, t),
      };
    }
    const safePts = pts ?? [];
    return {
      d: polylineToPath(safePts, cornerRadius),
      len: polylineLength(safePts),
      sample: (t: number) => pointOnPolyline(safePts, t),
    };
  }, [bezier, pts, cornerRadius]);

  if (!geom.d || geom.len <= 1e-3) return null;
  const state = drawPath(fr, start, dur, geom.len, {loopFrames: loopPulseFrames});
  const pulsePos = state.pulseT !== null ? geom.sample(state.pulseT) : null;

  return (
    <g>
      {trackOpacity > 0 && (
        <path
          d={geom.d}
          fill="none"
          stroke={color}
          strokeWidth={Math.max(2, strokeWidth * 0.7)}
          strokeLinecap="round"
          strokeLinejoin="round"
          opacity={trackOpacity}
        />
      )}
      {state.progress > 0 && glow > 0 && (
        <path
          d={geom.d}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth * 3.1}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={state.dasharray}
          strokeDashoffset={state.dashoffset}
          opacity={glow * 0.35}
        />
      )}
      {state.progress > 0 && (
        <path
          d={geom.d}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={state.dasharray}
          strokeDashoffset={state.dashoffset}
        />
      )}
      {pulsePos && state.pulseOpacity > 0.01 && (
        <g opacity={state.pulseOpacity}>
          <circle cx={pulsePos.x} cy={pulsePos.y} r={pulseRadius * 2.2} fill={color} opacity={0.28} />
          <circle cx={pulsePos.x} cy={pulsePos.y} r={pulseRadius} fill="#FFFFFF" stroke={color} strokeWidth={3} />
        </g>
      )}
    </g>
  );
};

export type LeaderPinProps = {
  fr: number;
  enterAt?: number;
  exitAt?: number;
  targetX: number;
  targetY: number;
  labelX: number;
  labelY: number;
  elbowX?: number;
  label: string;
  sublabel?: string;
  accentColor?: string;
  align?: 'left' | 'right';
};

export const LeaderPin: React.FC<LeaderPinProps> = ({
  fr,
  enterAt = 0,
  exitAt,
  targetX,
  targetY,
  labelX,
  labelY,
  elbowX,
  label,
  sublabel,
  accentColor = tok('accent', '#FF9F1C'),
  align,
}) => {
  if (fr < enterAt) return null;
  if (exitAt !== undefined && fr >= exitAt) return null;

  const side = align ?? (labelX >= targetX ? 'left' : 'right');
  const midX = elbowX ?? Math.round((targetX + labelX) / 2);
  const pts: Point2D[] = [
    [targetX, targetY],
    [midX, labelY],
    [labelX, labelY],
  ];
  const lineLen = polylineLength(pts);
  const lineState = drawPath(fr, enterAt, 10, lineLen, {pulse: false});
  const dotP = pop(fr, enterAt, 0.56);
  const badgeP = pop(fr, enterAt + 5, 0.62);
  const exitP = exitAt !== undefined ? prog(fr, exitAt - 6, 6) : 0;
  const opacity = 1 - exitP;
  const badgeScale = 0.88 + 0.12 * badgeP;

  return (
    <div style={{position: 'absolute', inset: 0, width: 1080, height: 1920, pointerEvents: 'none', opacity}}>
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
        <circle
          cx={targetX}
          cy={targetY}
          r={16 * dotP}
          fill="none"
          stroke={accentColor}
          strokeWidth={2.5}
          opacity={0.45 * Math.min(1, dotP)}
        />
        <circle
          cx={targetX}
          cy={targetY}
          r={7 * dotP}
          fill="#FFFFFF"
          stroke={accentColor}
          strokeWidth={3.5}
        />
        {lineState.progress > 0 && (
          <path
            d={polylineToPath(pts, 10)}
            fill="none"
            stroke={accentColor}
            strokeWidth={3.5}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray={lineState.dasharray}
            strokeDashoffset={lineState.dashoffset}
          />
        )}
      </svg>

      <div
        style={{
          position: 'absolute',
          left: labelX,
          top: labelY,
          transform: `translate(${side === 'right' ? '-100%' : '0%'}, -50%) scale(${badgeScale.toFixed(4)})`,
          transformOrigin: side === 'right' ? 'right center' : 'left center',
          opacity: clamp01(badgeP * 1.5),
          backgroundColor: withAlpha(tok('surface', '#172030'), 0.88),
          border: `1.5px solid ${withAlpha(accentColor, 0.58)}`,
          borderRadius: 14,
          padding: '10px 18px',
          backdropFilter: 'blur(14px)',
          WebkitBackdropFilter: 'blur(14px)',
          boxShadow: `0 12px 28px rgba(0,0,0,0.48), inset 0 1px 0 rgba(255,255,255,0.2)`,
          display: 'inline-flex',
          flexDirection: 'column',
          gap: 2,
          whiteSpace: 'nowrap',
        }}
      >
        <span
          style={{
            fontFamily: `${FONT.sans}, system-ui, sans-serif`,
            fontWeight: 700,
            fontSize: Math.max(SIZE.min, 32),
            lineHeight: 1.12,
            color: tok('text', '#F5F7FA'),
          }}
        >
          {label}
        </span>
        {sublabel && (
          <span
            style={{
              fontFamily: `${FONT.mono}, monospace`,
              fontWeight: 500,
              fontSize: Math.max(SIZE.min, 30),
              lineHeight: 1.1,
              color: accentColor,
            }}
          >
            {sublabel}
          </span>
        )}
      </div>
    </div>
  );
};
