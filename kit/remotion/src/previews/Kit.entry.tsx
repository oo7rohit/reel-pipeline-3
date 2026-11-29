import '@react-three/fiber';
import React, {useEffect, useMemo} from 'react';
import * as THREE from 'three';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {countUp} from '../lib/motion2d';
import type {PreviewEntry} from '../lib/preview';
import {C, FONT, SAFE, SIZE} from '../lib/tokens';
import {CameraHtml, LayerHtml, shake2d, type Key} from '../kit/camera2d';
import {KineticHook, TieredCaptions, type CaptionChunk} from '../kit/KineticType';
import {Stage, samplesFor} from '../kit/Stage';
import {pixelSpeed, rig} from '../kit/motion/camera';
import {DeviceFrame, GlassCard, LeaderPin, SignalPath, StudioBackdrop} from '../kit/TactileUI';

const col = (key: string, fallback: string): string => (C as Record<string, string>)[key] ?? fallback;

const CAM_KEYS: Key[] = [
  [0, {x: 540, y: 960, zoom: 1.0, rot: 0}],
  [45, {x: 540, y: 930, zoom: 1.04, rot: -0.3}],
  [120, {x: 540, y: 950, zoom: 1.02, rot: 0.25}],
];

const DEMO_CHUNKS: CaptionChunk[] = [
  {text: 'Tactile UI + Stage 3D', from: 52, to: 115, accentWord: 'Stage'},
  {text: 'Safe-core verified', from: 116, to: 175, accentWord: 'Safe-core'},
];

const HeroMesh: React.FC<{fr: number}> = ({fr}) => {
  const geo = useMemo(() => new THREE.OctahedronGeometry(0.95, 0), []);
  useEffect(() => () => geo.dispose(), [geo]);
  const spin = fr * 0.045;
  return (
    <>
      <directionalLight position={[3, 4, 5]} intensity={2.2} color="#fff4df" />
      <pointLight position={[-3, 1.5, 2.5]} intensity={4.0} color={col('accent_2', '#22D3EE')} />
      <mesh geometry={geo} rotation={[0.45 + spin * 0.6, spin, 0.15]}>
        <meshStandardMaterial
          color={col('accent', '#FF9F1C')}
          metalness={0.82}
          roughness={0.22}
          envMapIntensity={1.4}
        />
      </mesh>
    </>
  );
};

const KitPreview: React.FC = () => {
  const fr = useCurrentFrame();
  const accent = col('accent', '#FF9F1C');
  const accent2 = col('accent_2', '#22D3EE');
  const ok = col('ok', '#34D399');

  const stageRig = useMemo(
    () =>
      rig([
        {at: 0, pos: new THREE.Vector3(0, 0.4, 4.2), look: new THREE.Vector3(0, 0, 0), mm: 40},
        {at: 90, pos: new THREE.Vector3(1.1, 0.7, 3.6), look: new THREE.Vector3(0, 0, 0), mm: 48},
        {at: 180, pos: new THREE.Vector3(0, 0.4, 4.2), look: new THREE.Vector3(0, 0, 0), mm: 40},
      ]),
    [],
  );

  return (
    <StudioBackdrop fr={fr}>
      <CameraHtml fr={fr} keys={CAM_KEYS} handheld={0.28} shake={shake2d(fr, 18, 12, 10)}>
        {/* Subtle depth backdrop layer */}
        <LayerHtml depth={0.35}>
          <div
            style={{
              position: 'absolute',
              left: 160,
              top: 260,
              width: 760,
              height: 760,
              borderRadius: '50%',
              border: `1px solid ${col('line', '#2E3C54')}`,
              opacity: 0.35,
            }}
          />
        </LayerHtml>

        {/* Primary UI & hardware mechanism inside UI-safe core */}
        <LayerHtml depth={1.0}>
          <KineticHook
            fr={fr}
            beats="b01"
            highlightWords={['placeholder']}
            y={246}
            fontSize={72}
            untilFrame={50}
          />

          <GlassCard fr={fr} enterAt={-6} x={92} y={450} width={840} height={136} accentColor={accent2}>
            <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center'}}>
              <div style={{display: 'flex', flexDirection: 'column', gap: 6}}>
                <span style={{fontFamily: FONT.mono, fontSize: SIZE.min, color: accent2}}>KIT v3 PREVIEW</span>
                <span style={{fontFamily: FONT.sans, fontWeight: 700, fontSize: 38, color: col('text', '#F5F7FA')}}>
                  Tactile UI · Stage · Motion
                </span>
              </div>
              <span style={{fontFamily: FONT.mono, fontWeight: 700, fontSize: 44, color: ok}}>
                {countUp(fr, 6, 36, 0, 100)}%
              </span>
            </div>
          </GlassCard>

          <DeviceFrame fr={fr} enterAt={-4} x={108} y={706} width={380} height={520} xrayProgress={0.35}>
            <svg width={352} height={492} style={{position: 'absolute', inset: 0}}>
              <SignalPath
                fr={fr}
                start={6}
                dur={24}
                pts={[
                  [56, 110],
                  [176, 110],
                  [176, 245],
                  [296, 245],
                  [296, 395],
                ]}
                color={accent2}
                loopPulseFrames={30}
              />
            </svg>
          </DeviceFrame>

          <GlassCard fr={fr} enterAt={10} x={516} y={706} width={416} height={520} padding={16} accentColor={accent}>
            <div style={{position: 'relative', width: 380, height: 410, borderRadius: 16, overflow: 'hidden'}}>
              <Stage
                fr={fr}
                width={380}
                height={410}
                pose={(t) => {
                  const p = stageRig(t);
                  return {
                    pos: [p.pos.x, p.pos.y, p.pos.z],
                    target: [p.look.x, p.look.y, p.look.z],
                    fov: 42,
                  };
                }}
                palette={{
                  bg: col('bg', '#0C1018'),
                  fog: col('bg_fog', '#111927'),
                  warmStrip: accent,
                  coolStrip: accent2,
                }}
                rise={{color: accent, strength: 0.16}}
                horizon={{y: 0.34, color: accent2, strength: 0.12}}
                samples={samplesFor(pixelSpeed(stageRig, fr), 0.3)}
                bloom={0.8}
              >
                <HeroMesh fr={fr} />
              </Stage>
            </div>
            <div style={{marginTop: 14, textAlign: 'center', fontFamily: FONT.mono, fontSize: SIZE.min, color: accent}}>
              Stage + Shutter 3D
            </div>
          </GlassCard>

          <LeaderPin
            fr={fr}
            enterAt={20}
            targetX={298}
            targetY={965}
            labelX={560}
            labelY={646}
            label="Signal Trace"
            sublabel="drawPath()"
            accentColor={accent}
          />
        </LayerHtml>

        {/* Near foreground depth accents */}
        <LayerHtml depth={1.25} pointerEvents="none">
          <div
            style={{
              position: 'absolute',
              left: 60,
              top: 1580,
              width: 300,
              height: 300,
              borderRadius: '50%',
              background: `radial-gradient(circle, ${accent2}22 0%, transparent 70%)`,
              filter: 'blur(18px)',
            }}
          />
        </LayerHtml>
      </CameraHtml>

      {/* Safe-zone guide overlay */}
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0, pointerEvents: 'none'}}>
        <rect
          x={SAFE.x0}
          y={SAFE.y0}
          width={SAFE.x1 - SAFE.x0}
          height={SAFE.y1 - SAFE.y0}
          fill="none"
          stroke={accent2}
          strokeOpacity={0.28}
          strokeWidth={2}
          strokeDasharray="10 8"
        />
      </svg>

      <TieredCaptions fr={fr} chunks={DEMO_CHUNKS} hideBeats={['b01']} />
    </StudioBackdrop>
  );
};

export default {
  id: 'KitPreview',
  component: KitPreview,
  durationInFrames: 180,
} satisfies PreviewEntry;
