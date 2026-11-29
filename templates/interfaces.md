<!--
Template for pipeline/interfaces.md. Fix shared contracts BEFORE building Acts.
Copy Provide/Use blocks verbatim into node prompts.
-->
# Interfaces: {{REEL TITLE}}

| Interface | Provided by | Used by |
|---|---|---|
| Core lib (`src/lib/*`) & kits (`src/kit/*`) | `setup.remotion` | Every Remotion/Three.js Act & `assembly` |
| Shared world (`src/world/*`) | `setup.world` | Every Act |
| Act components & events (`src/steps/ActNN*`) | `actNN.*` | `assembly` |

## Core Library & Kits (`setup.remotion`)

```ts
// src/lib/beats.ts (pure TS — zero React/Remotion imports so `pipe3 events` loads it directly)
export const FPS: 30;
export const HANDLE: 15;
export const TOTAL_FRAMES: number;
export function beatStart(id: string): number;
export function beatEnd(id: string): number;
export function wordsOfBeat(beatId: string | string[]): Array<{w: string; start: number; end: number; frame: number; endFrame: number; beat: string}>;
export function wordFrame(beatId: string | string[], phrase: string, n?: number): number;
export function stepWindow(firstBeat: string, lastBeat: string): {from: number; durationInFrames: number};
export function clipFrames(beats: string[]): number;

// src/lib/vo.ts
export function useVoFrame(win: {from: number}): number;

// src/lib/tokens.ts (reads src/lib/style_tokens.json)
export const C: Record<string, string>;
export const FONT: {sans: string; mono: string; label: number; headline: number};
export const SIZE: {headlineMin: number; headlineMax: number; label: number; unit: number; min: number};
export const SAFE: {x0: number; x1: number; y0: number; y1: number; upperX0: number; upperX1: number; upperY1: number; captionY0: number; captionY1: number; uiTopY: number; uiBottomY: number};

// src/lib/fonts.ts & src/lib/preview.ts
export function loadFonts(): void;
export type PreviewEntry = {id: string; component: React.FC; durationInFrames: number; width?: number; height?: number; fps?: number};

// src/lib/motion2d.ts
export type Point2D = [number, number];
export function prog(fr: number, start: number, dur?: number, ease?: (t: number) => number): number;
export function spring2d(fr: number, start: number, opts?: {freq?: number; damp?: number; fps?: number}): number;
export function pop(fr: number, start: number, damp?: number): number;
export function slam2d(fr: number, start: number, dur?: number, overshoot?: number): number;
export function anticipate(fr: number, start: number, dur?: number, back?: number, anticDur?: number): number;
export function stagger2d(fr: number, start: number, index: number, opts?: {step?: number; dur?: number; damp?: number; spring?: boolean}): number;
export function countUp(fr: number, start: number, dur: number, from: number, to: number, decimals?: number): string;
export function wobble2d(fr: number, at: number, amp?: number, decay?: number, freq?: number): number;
export function polylineLength(pts: readonly Point2D[]): number;
export function pointOnPolyline(pts: readonly Point2D[], t: number): {x: number; y: number; angleDeg: number; totalLen: number};
export function cubicPoint(p0: Point2D, p1: Point2D, p2: Point2D, p3: Point2D, t: number): {x: number; y: number; angleDeg: number};
export function polylineToPath(pts: readonly Point2D[], cornerRadius?: number): string;
export function drawPath(fr: number, start: number, dur: number, length: number, opts?: {ease?: (t: number) => number; loopFrames?: number; pulse?: boolean}): {progress: number; dasharray: string; dashoffset: number; pulseT: number | null; pulseOpacity: number};

// src/lib/events.ts
export type SoundEvent = {id: string; fr: number; dur?: number; what: string; x?: number; kind?: string};
export function eventAt(id: string, fr: number, what: string, opts?: {dur?: number; x?: number; kind?: string}): SoundEvent;
export function mergeEvents(...groups: SoundEvent[][]): SoundEvent[];

// src/kit/camera2d.tsx (SVG: Camera/Layer; HTML glassmorphic UI & canvas: CameraHtml/LayerHtml, aliased as Camera2D/Layer2D)
export const Camera: React.FC<{fr?: number; cam?: Partial<Cam>; keys?: Key[]; handheld?: number; seed?: number; shake?: Offset | Offset[]; background?: string; children: React.ReactNode}>;
export const Layer: React.FC<{depth: number; children: React.ReactNode; opacity?: number}>;
export const CameraHtml: React.FC<{fr?: number; cam?: Partial<Cam>; keys?: Key[]; handheld?: number; seed?: number; shake?: Offset | Offset[]; background?: string; children: React.ReactNode}>;
export const LayerHtml: React.FC<{depth: number; children: React.ReactNode; opacity?: number; pointerEvents?: React.CSSProperties['pointerEvents']}>;
export const Camera2D: typeof CameraHtml;
export const Layer2D: typeof LayerHtml;
export function shake2d(fr: number, start: number, strength?: number, dur?: number): Offset;

// src/kit/TactileUI.tsx (@speedy_devv-style studio backdrop, glass cards, hardware bezels, leader pins & signal traces)
export const StudioBackdrop: React.FC<StudioBackdropProps>;
export const GlassCard: React.FC<GlassCardProps>;
export const DeviceFrame: React.FC<DeviceFrameProps>;
export const LeaderPin: React.FC<LeaderPinProps>;
export const SignalPath: React.FC<SignalPathProps>;

// src/kit/KineticType.tsx
export const KineticHook: React.FC<KineticHookProps>;
export const TieredCaptions: React.FC<TieredCaptionsProps>;

// src/kit/Stage.tsx (+ src/kit/motion/*: time, parts, mech, physics, budget, fx, camera, shutter)
export const Stage: React.FC<StageProps>;
```

## Shared World (`setup.world`)

```ts
// src/world/StagePreset.tsx — reel-tuned Stage wrapper with locked palette, fog, horizon, and bokeh
export const ReelStage: React.FC<{fr: number; pose: StagePose | ((t: number) => StagePose); samples?: number; bloom?: number; children: React.ReactNode}>;

// src/world/poses.ts — exact handoff camera poses between Acts
export const POSE_ACT01_END: StagePose;
// ...
```

## Act Contract (every `actNN.*` node)

```ts
// src/steps/ActNN.events.ts — pure module (NO React/three/DOM imports so `pipe3 events` can evaluate via Node)
export const ACTNN_EVENTS: SoundEvent[];

// src/steps/ActNN.tsx
export const ACTNN_WINDOW: {from: number; durationInFrames: number};
export const ActNN: React.FC<{win: {from: number; durationInFrames: number}}>;
```
