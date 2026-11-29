import React, {createContext, useContext} from 'react';
import {Easing, interpolate} from 'remotion';

export type Cam = {x: number; y: number; zoom: number; rot: number};
export type Offset = {x: number; y: number; rot: number};
export const CAM0: Cam = {x: 540, y: 960, zoom: 1, rot: 0};
const W = 1080;
const H = 1920;
const CX = W / 2;
const CY = H / 2;

export type Key = [frame: number, cam: Partial<Cam>, ease?: (t: number) => number];
const inOut = Easing.bezier(0.45, 0, 0.55, 1);

export const camAt = (fr: number, keys: Key[]): Cam => {
  if (!keys.length) return {...CAM0};
  let prev: Cam = {...CAM0, ...keys[0][1], zoom: Math.max(1e-4, keys[0][1].zoom ?? CAM0.zoom)};
  if (fr <= keys[0][0]) return prev;
  for (let i = 1; i < keys.length; i++) {
    const [k1, c1, e = inOut] = keys[i];
    const next: Cam = {...prev, ...c1, zoom: Math.max(1e-4, c1.zoom ?? prev.zoom)};
    const k0 = keys[i - 1][0];
    if (k1 <= k0) {
      prev = next;
      continue;
    }
    if (fr < k1) {
      const t = interpolate(fr, [k0, k1], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: e});
      return {
        x: prev.x + (next.x - prev.x) * t,
        y: prev.y + (next.y - prev.y) * t,
        zoom: Math.exp(Math.log(prev.zoom) + (Math.log(next.zoom) - Math.log(prev.zoom)) * t),
        rot: prev.rot + (next.rot - prev.rot) * t,
      };
    }
    prev = next;
  }
  return prev;
};

export const shake2d = (fr: number, start: number, strength = 20, dur = 14): Offset => {
  const k = (fr - start) / Math.max(1, dur);
  if (k < 0 || k > 1) return {x: 0, y: 0, rot: 0};
  const a = strength * (1 - k) * (1 - k);
  const t = fr - start;
  return {x: a * Math.sin(t * 2.3 + 0.5), y: a * 0.8 * Math.cos(t * 2.9), rot: a * 0.03 * Math.sin(t * 1.7)};
};

export const handheld = (fr: number, amount = 0.5, seed = 0): Offset => ({
  x: amount * (Math.sin(fr * 0.031 + seed) * 6 + Math.sin(fr * 0.077 + seed * 2.1) * 4),
  y: amount * (Math.sin(fr * 0.027 + seed * 1.3 + 1) * 6 + Math.sin(fr * 0.069 + seed * 0.7) * 3),
  rot: amount * (Math.sin(fr * 0.019 + seed * 0.5) * 0.25 + Math.sin(fr * 0.053 + seed) * 0.1),
});

export const parallax = (cam: Cam, depth = 1) => {
  const x = CX + (cam.x - CX) * depth;
  const y = CY + (cam.y - CY) * depth;
  const z = Math.pow(Math.max(1e-4, cam.zoom), depth);
  return `translate(${CX} ${CY}) rotate(${cam.rot}) scale(${z}) translate(${-x} ${-y})`;
};

export const cssParallax = (cam: Cam, depth = 1) => {
  const x = CX + (cam.x - CX) * depth;
  const y = CY + (cam.y - CY) * depth;
  const z = Math.pow(Math.max(1e-4, cam.zoom), depth);
  return `translate(${CX}px, ${CY}px) rotate(${cam.rot}deg) scale(${z}) translate(${-x}px, ${-y}px)`;
};

export const inverse = (cam: Cam, depth: number) => {
  const x = CX + (cam.x - CX) * depth;
  const y = CY + (cam.y - CY) * depth;
  const z = Math.pow(Math.max(1e-4, cam.zoom), depth);
  return `translate(${x} ${y}) scale(${1 / z}) rotate(${-cam.rot}) translate(${-CX} ${-CY})`;
};

export const cssInverse = (cam: Cam, depth: number) => {
  const x = CX + (cam.x - CX) * depth;
  const y = CY + (cam.y - CY) * depth;
  const z = Math.pow(Math.max(1e-4, cam.zoom), depth);
  return `translate(${x}px, ${y}px) scale(${1 / z}) rotate(${-cam.rot}deg) translate(${-CX}px, ${-CY}px)`;
};

export const toScreen = (cam: Cam, p: [number, number], depth = 1): [number, number] => {
  const x = CX + (cam.x - CX) * depth;
  const y = CY + (cam.y - CY) * depth;
  const z = Math.pow(Math.max(1e-4, cam.zoom), depth);
  const dx = (p[0] - x) * z;
  const dy = (p[1] - y) * z;
  const r = (cam.rot * Math.PI) / 180;
  return [CX + dx * Math.cos(r) - dy * Math.sin(r), CY + dx * Math.sin(r) + dy * Math.cos(r)];
};

const Ctx = createContext<{cam: Cam; depth: number}>({cam: CAM0, depth: 1});
export const useCam = () => useContext(Ctx).cam;
export const NearLayer = createContext<React.ReactNode>(null);

export type CameraProps = {
  fr?: number;
  cam?: Partial<Cam>;
  keys?: Key[];
  handheld?: number;
  seed?: number;
  shake?: Offset | Offset[];
  background?: string;
  children: React.ReactNode;
};

const resolveCamRig = ({fr = 0, cam, keys, handheld: hh = 0, seed = 0, shake: sh}: Omit<CameraProps, 'background' | 'children'>) => {
  const c: Cam = keys ? camAt(fr, keys) : {...CAM0, ...cam};
  const offs = [hh ? handheld(fr, hh, seed) : null, ...(Array.isArray(sh) ? sh : sh ? [sh] : [])].filter(Boolean) as Offset[];
  const o = offs.reduce((a, b) => ({x: a.x + b.x, y: a.y + b.y, rot: a.rot + b.rot}), {x: 0, y: 0, rot: 0});
  const pad = offs.length ? 1.03 : 1;
  return {c, o, pad};
};

// SVG 2.5D camera for vector scenes
export const Camera: React.FC<CameraProps> = ({fr = 0, cam, keys, handheld: hh = 0, seed = 0, shake: sh, background, children}) => {
  const near = useContext(NearLayer);
  const {c, o, pad} = resolveCamRig({fr, cam, keys, handheld: hh, seed, shake: sh});
  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{position: 'absolute', inset: 0, overflow: 'hidden', background}}>
      <g transform={`translate(${CX + o.x} ${CY + o.y}) rotate(${o.rot}) scale(${pad}) translate(${-CX} ${-CY})`}>
        <Ctx.Provider value={{cam: c, depth: 1}}>
          <g transform={parallax(c, 1)}>
            <NearLayer.Provider value={null}>{children}</NearLayer.Provider>
            {near && <Layer depth={1.3}>{near}</Layer>}
          </g>
        </Ctx.Provider>
      </g>
    </svg>
  );
};

export const Layer: React.FC<{depth: number; children: React.ReactNode; opacity?: number}> = ({depth, children, opacity}) => {
  const {cam, depth: parent} = useContext(Ctx);
  return (
    <Ctx.Provider value={{cam, depth}}>
      <g transform={`${inverse(cam, parent)} ${parallax(cam, depth)}`} opacity={opacity}>
        {children}
      </g>
    </Ctx.Provider>
  );
};

// HTML/CSS 2.5D camera for Tactile UI glassmorphic cards, backdropFilter, <canvas>, and mixed DOM+SVG scenes
export const CameraHtml: React.FC<CameraProps> = ({fr = 0, cam, keys, handheld: hh = 0, seed = 0, shake: sh, background, children}) => {
  const near = useContext(NearLayer);
  const {c, o, pad} = resolveCamRig({fr, cam, keys, handheld: hh, seed, shake: sh});
  return (
    <div style={{position: 'absolute', inset: 0, width: W, height: H, overflow: 'hidden', background}}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          transformOrigin: '0 0',
          transform: `translate(${CX + o.x}px, ${CY + o.y}px) rotate(${o.rot}deg) scale(${pad}) translate(${-CX}px, ${-CY}px)`,
        }}
      >
        <Ctx.Provider value={{cam: c, depth: 1}}>
          <div style={{position: 'absolute', inset: 0, transformOrigin: '0 0', transform: cssParallax(c, 1)}}>
            <NearLayer.Provider value={null}>{children}</NearLayer.Provider>
            {near && <LayerHtml depth={1.3}>{near}</LayerHtml>}
          </div>
        </Ctx.Provider>
      </div>
    </div>
  );
};

export const LayerHtml: React.FC<{depth: number; children: React.ReactNode; opacity?: number; pointerEvents?: React.CSSProperties['pointerEvents']}> = ({
  depth,
  children,
  opacity,
  pointerEvents,
}) => {
  const {cam, depth: parent} = useContext(Ctx);
  return (
    <Ctx.Provider value={{cam, depth}}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          transformOrigin: '0 0',
          transform: `${cssInverse(cam, parent)} ${cssParallax(cam, depth)}`,
          opacity,
          pointerEvents,
        }}
      >
        {children}
      </div>
    </Ctx.Provider>
  );
};

// Convenience aliases matching `Camera2D` / `Layer2D` references in docs and style packs.
export const Camera2D = CameraHtml;
export const Layer2D = LayerHtml;
