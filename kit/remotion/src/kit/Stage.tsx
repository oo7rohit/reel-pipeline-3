// Generalized atmospheric 3D Stage (from charles.zhengg's Stage pattern).
// Combines: single Neutral/ACES renderer setup, procedural PMREM reflections, screen-space gradient
// Ground + lit horizon band (so frames never have a dead black void), exponential fog, near-lens
// bokeh puffs, Shutter sub-frame motion blur + HDR bloom + soft DOF layer, Finish grain/vignette,
// and optional graded near-lens foreground blur.
import React, {useEffect, useMemo, useRef} from 'react';
import {AbsoluteFill} from 'remotion';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';
import {ThreeCanvas} from './three-canvas';
import {Finish} from './finish';
import {Shutter, blurSamples} from './motion/shutter';
import {puffs} from './motion/fx';
import {rand} from './motion/time';
import {HdriEnvironment, type HdriSpec} from './assets/Hdri';

export type StagePose = {
  pos: [number, number, number];
  target: [number, number, number];
  fov: number;
  up?: [number, number, number];
};

export type StagePalette = {
  bg: string;
  fog: string;
  zenith?: string;
  warmStrip?: string;
  coolStrip?: string;
  bokeh?: [number, number, number]; // linear RGB tint for near-lens dust
};

export type StageProps = {
  fr: number;
  pose: StagePose | ((t: number) => StagePose);
  palette: StagePalette;
  width?: number;
  height?: number;
  fog?: number;
  dust?: number;
  dustSeed?: number;
  bloom?: number; // 0..1 scales HDR bloom strength
  samples?: number;
  shutter?: number;
  soft?: {layer?: number; px: number} | null;
  transparent?: boolean;
  toneMapping?: THREE.ToneMapping;
  exposure?: number;
  rise?: {color: string; strength: number};
  horizon?: {y: number; color: string; strength: number};
  nearBlur?: {from: number; px: number};
  // Real photographed light + reflections (assets/Hdri.tsx) instead of the procedural gradient dome.
  hdri?: HdriSpec;
  children: React.ReactNode;
};

const DEFAULT_W = 1080;
const DEFAULT_H = 1920;

const RendererSetup: React.FC<{toneMapping: THREE.ToneMapping; exposure: number}> = ({toneMapping, exposure}) => {
  const gl = useThree((s) => s.gl);
  useEffect(() => {
    gl.toneMapping = toneMapping;
    gl.toneMappingExposure = exposure;
    gl.outputColorSpace = THREE.SRGBColorSpace;
    gl.shadowMap.enabled = true;
    gl.shadowMap.type = THREE.PCFSoftShadowMap;
  }, [gl, toneMapping, exposure]);
  return null;
};

const Environment: React.FC<{palette: StagePalette}> = ({palette}) => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  useEffect(() => {
    const pm = new THREE.PMREMGenerator(gl);
    const env = new THREE.Scene();
    const dome = new THREE.Mesh(
      new THREE.SphereGeometry(20, 32, 16),
      new THREE.ShaderMaterial({
        side: THREE.BackSide,
        uniforms: {
          top: {value: new THREE.Color(palette.zenith ?? '#1a2a4a')},
          bot: {value: new THREE.Color(palette.fog)},
        },
        vertexShader: 'varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }',
        fragmentShader: 'uniform vec3 top, bot; varying vec3 vP; void main(){ gl_FragColor = vec4(mix(bot, top, smoothstep(-0.2, 0.9, vP.z)), 1.); }',
      }),
    );
    env.add(dome);
    const warm = new THREE.Mesh(
      new THREE.PlaneGeometry(14, 1.8),
      new THREE.MeshBasicMaterial({color: new THREE.Color(palette.warmStrip ?? '#ffb36b').multiplyScalar(1.8), side: THREE.DoubleSide}),
    );
    warm.position.set(-6, -10, 3);
    warm.lookAt(0, 0, 1.5);
    env.add(warm);
    const soft = new THREE.Mesh(
      new THREE.PlaneGeometry(9, 5),
      new THREE.MeshBasicMaterial({color: new THREE.Color('#dfe8ff').multiplyScalar(0.9), side: THREE.DoubleSide}),
    );
    soft.position.set(2, -11, 5);
    soft.lookAt(0, 0, 0);
    env.add(soft);
    const cool = new THREE.Mesh(
      new THREE.PlaneGeometry(22, 0.6),
      new THREE.MeshBasicMaterial({color: new THREE.Color(palette.coolStrip ?? '#38bdf8').multiplyScalar(0.7), side: THREE.DoubleSide}),
    );
    cool.position.set(0, 12, 9);
    cool.lookAt(0, 0, 0);
    env.add(cool);
    const rt = pm.fromScene(env, 0.04);
    scene.environment = rt.texture;
    return () => {
      scene.environment = null;
      dome.geometry.dispose();
      (dome.material as THREE.Material).dispose();
      warm.geometry.dispose();
      (warm.material as THREE.Material).dispose();
      soft.geometry.dispose();
      (soft.material as THREE.Material).dispose();
      cool.geometry.dispose();
      (cool.material as THREE.Material).dispose();
      rt.dispose();
      pm.dispose();
    };
  }, [gl, scene, palette.zenith, palette.fog, palette.warmStrip, palette.coolStrip]);
  return null;
};

const Ground: React.FC<{
  layer: number;
  palette: StagePalette;
  rise: {color: string; strength: number} | null;
  horizon: {y: number; color: string; strength: number} | null;
}> = ({layer, palette, rise, horizon}) => {
  const ref = useRef<THREE.Mesh>(null);
  useEffect(() => {
    if (ref.current) ref.current.layers.set(layer);
  }, [layer]);
  const mat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          bg: {value: new THREE.Color(palette.bg)},
          fogc: {value: new THREE.Color(palette.fog)},
          tint: {value: new THREE.Color(rise?.color ?? '#000000')},
          k: {value: rise?.strength ?? 0},
          hz: {value: new THREE.Color(horizon?.color ?? '#000000')},
          hy: {value: horizon?.y ?? 0.5},
          hk: {value: horizon?.strength ?? 0},
        },
        vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.9999, 1.); }',
        fragmentShader: `uniform vec3 bg, fogc, tint, hz; uniform float k, hy, hk; varying vec2 vUv;
          void main(){
            vec3 c = mix(fogc, bg, smoothstep(0.28, 0.96, vUv.y));
            c += tint * k * smoothstep(0.64, 0.0, vUv.y) * (0.6 + 0.4 * sin(vUv.x * 3.1));
            float d = vUv.y - hy;
            float band = exp(-d * d / (d < 0.0 ? 0.022 : 0.055));
            c += hz * hk * band;
            gl_FragColor = vec4(c, 1.);
          }`,
        depthWrite: false,
        depthTest: false,
      }),
    [palette.bg, palette.fog, rise?.color, rise?.strength, horizon?.color, horizon?.y, horizon?.strength],
  );
  useEffect(() => () => mat.dispose(), [mat]);
  return (
    <mesh ref={ref} renderOrder={-100} frustumCulled={false} material={mat}>
      <planeGeometry args={[2, 2]} />
    </mesh>
  );
};

type Dust = ReturnType<typeof puffs>;

const placeDust = (
  dust: Dust,
  cam: THREE.PerspectiveCamera,
  p: StagePose,
  seed: number,
  t: number,
  aspect: number,
  rgb: [number, number, number],
) => {
  const f = new THREE.Vector3();
  const r = new THREE.Vector3();
  const u = new THREE.Vector3();
  cam.getWorldDirection(f);
  r.crossVectors(f, cam.up).normalize();
  u.crossVectors(r, f).normalize();
  const hw = Math.tan((p.fov * Math.PI) / 360);
  dust.begin();
  for (let i = 0; i < dust.max; i++) {
    const depth = 0.8 + Math.pow(rand(seed, i, 1), 2.2) * 7.5;
    const ox = (rand(seed, i, 2) - 0.5) * 2 * depth * hw * aspect + Math.sin(t * 0.021 + i) * 0.08;
    const oy = (rand(seed, i, 3) - 0.5) * 2 * depth * hw + Math.cos(t * 0.017 + i * 1.3) * 0.08;
    const pos = new THREE.Vector3().copy(cam.position).addScaledVector(f, depth).addScaledVector(r, ox).addScaledVector(u, oy);
    const frameWidth = depth * hw * 2 * aspect;
    const size = frameWidth * (0.01 + Math.pow(rand(seed, i, 4), 4) * (depth < 3 ? 0.11 : 0.045));
    const a = (0.025 + rand(seed, i, 5) * 0.14) * (depth < 2 ? 1.1 : depth < 3 ? 0.5 : 0.7);
    const w = 0.6 + 0.8 * rand(seed, i, 6);
    dust.add(pos, size, [rgb[0] * w, rgb[1] * w, rgb[2] * w], a, rand(seed, i, 7) * 6.28);
  }
  dust.end();
};

const applyStagePose = (cam: THREE.PerspectiveCamera, p: StagePose) => {
  cam.fov = p.fov;
  cam.position.set(...p.pos);
  cam.up.set(...(p.up ?? [0, 1, 0]));
  cam.lookAt(...p.target);
  cam.updateMatrixWorld();
  cam.updateProjectionMatrix();
};

const ShutterPass: React.FC<{
  fr: number;
  pose: StageProps['pose'];
  samples: number;
  shutter: number;
  bloom: number;
  soft: StageProps['soft'];
  dust: Dust | null;
  dustSeed: number;
  aspect: number;
  bokehRgb: [number, number, number];
}> = ({fr, pose, samples, shutter, bloom, soft, dust, dustSeed, aspect, bokehRgb}) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  const poseAt = (t: number) => (typeof pose === 'function' ? pose(t) : pose);
  const posePass = (t: number) => {
    const p = poseAt(t);
    applyStagePose(camera, p);
    if (dust) placeDust(dust, camera, p, dustSeed, t, aspect, bokehRgb);
  };
  return (
    <Shutter
      fr={fr}
      pose={posePass}
      samples={samples}
      shutter={shutter}
      bloom={bloom > 0 ? {strength: 0.22 * bloom, radius: 0.35, threshold: 1.0} : false}
      soft={soft ? {layer: soft.layer ?? 1, px: soft.px} : null}
    />
  );
};

const PosePlain: React.FC<{pose: StageProps['pose']; fr: number}> = ({pose, fr}) => {
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
  applyStagePose(camera, typeof pose === 'function' ? pose(fr) : pose);
  return null;
};

export const Stage: React.FC<StageProps> = ({
  fr,
  pose,
  palette,
  width = DEFAULT_W,
  height = DEFAULT_H,
  fog = 0.045,
  dust = 22,
  dustSeed = 7,
  bloom = 1,
  samples = 1,
  shutter = 0.32,
  soft = null,
  transparent = false,
  toneMapping = THREE.NeutralToneMapping,
  exposure = 1.0,
  rise,
  horizon,
  nearBlur,
  hdri,
  children,
}) => {
  const first = typeof pose === 'function' ? pose(fr) : pose;
  const dustObj = useMemo(() => (transparent || dust <= 0 ? null : puffs(dust, {blend: 'add', soft: 0})), [transparent, dust]);
  useEffect(() => {
    if (!dustObj) return;
    return () => {
      dustObj.mesh.geometry.dispose();
      (dustObj.mesh.material as THREE.Material).dispose();
    };
  }, [dustObj]);
  const fogArgs = useMemo<[THREE.Color, number]>(() => [new THREE.Color(palette.fog), fog], [palette.fog, fog]);
  const softLayer = soft ? soft.layer ?? 1 : 0;

  return (
    <AbsoluteFill style={{background: transparent ? 'transparent' : palette.bg}}>
      {transparent ? (
        <ThreeCanvas
          width={width}
          height={height}
          camera={{fov: first.fov, position: first.pos, near: 0.05, far: 400}}
          gl={{alpha: true, antialias: true}}
        >
          <RendererSetup toneMapping={toneMapping} exposure={exposure} />
          {hdri ? <HdriEnvironment {...hdri} /> : <Environment palette={palette} />}
          <fogExp2 attach="fog" args={fogArgs} />
          <ambientLight color={palette.fog} intensity={0.22} />
          {children}
          <PosePlain pose={pose} fr={fr} />
        </ThreeCanvas>
      ) : (
        <Finish fr={fr} bloom={0}>
          <ThreeCanvas width={width} height={height} camera={{fov: first.fov, position: first.pos, near: 0.05, far: 400}}>
            <RendererSetup toneMapping={toneMapping} exposure={exposure} />
            {hdri ? <HdriEnvironment {...hdri} /> : <Environment palette={palette} />}
            <fogExp2 attach="fog" args={fogArgs} />
            <ambientLight color={palette.fog} intensity={0.22} />
            <Ground layer={softLayer} palette={palette} rise={rise ?? null} horizon={horizon ?? null} />
            {dustObj ? <primitive object={dustObj.mesh} /> : null}
            {children}
            <ShutterPass
              fr={fr}
              pose={pose}
              samples={samples}
              shutter={shutter}
              bloom={bloom}
              soft={soft}
              dust={dustObj}
              dustSeed={dustSeed}
              aspect={width / height}
              bokehRgb={palette.bokeh ?? [1.0, 0.72, 0.35]}
            />
          </ThreeCanvas>
        </Finish>
      )}
      {!transparent && nearBlur ? (
        <AbsoluteFill style={{pointerEvents: 'none'}}>
          <div
            style={{
              position: 'absolute',
              left: 0,
              right: 0,
              top: `${nearBlur.from * 100}%`,
              bottom: 0,
              backdropFilter: `blur(${nearBlur.px}px)`,
              WebkitBackdropFilter: `blur(${nearBlur.px}px)`,
              maskImage: 'linear-gradient(to bottom, rgba(0,0,0,0), rgba(0,0,0,1) 55%)',
              WebkitMaskImage: 'linear-gradient(to bottom, rgba(0,0,0,0), rgba(0,0,0,1) 55%)',
            }}
          />
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};

export const samplesFor = (px: number, shutter = 0.32) => blurSamples(px, shutter);
