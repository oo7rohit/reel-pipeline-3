// Scanned PBR surfaces (Poly Haven, ambientCG) on your own geometry: wood, brushed metal, concrete,
// fabric, asphalt. A bevelled box with a real oak texture reads as furniture; a bare box never does.
//
//   <mesh geometry={plank}>
//     <PbrMaterial dir="assets/textures/brown_planks_03" repeat={[2, 1]} />
//   </mesh>
//
// `dir` holds the maps and a material.json written by `pipe3 assets get`:
//   {"maps": {"color": "..._diff_2k.jpg", "normal": "..._nor_gl_2k.jpg", "arm": "..._arm_2k.jpg"}, "size_m": [1, 1]}
// Map roles: color, normal (OpenGL convention), roughness, metalness, ao, arm (AO/rough/metal packed
// in R/G/B), displacement, alpha, emissive. Or pass `maps` directly with public paths.
import React from 'react';
import * as THREE from 'three';
import type {MeshStandardMaterialProps} from '@react-three/fiber';
import {assetUrl, loadJson, useLoaded} from './load';

export type PbrRole = 'color' | 'normal' | 'roughness' | 'metalness' | 'ao' | 'arm' | 'displacement' | 'alpha' | 'emissive';
export type PbrMaps = Partial<Record<PbrRole, string>>;
export type MaterialJson = {maps: PbrMaps; size_m?: [number, number]; source?: string; license?: string};

export type PbrOptions = {
  repeat?: number | [number, number];
  rotation?: number; // degrees
  normalScale?: number;
  displacementScale?: number; // metres; needs a subdivided mesh, else leave 0
};

export type PbrProps = Partial<
  Pick<
    THREE.MeshStandardMaterialParameters,
    'map' | 'normalMap' | 'normalScale' | 'roughnessMap' | 'metalnessMap' | 'aoMap' | 'displacementMap' |
    'displacementScale' | 'alphaMap' | 'transparent' | 'emissiveMap' | 'emissive' | 'roughness' | 'metalness'
  >
>;

const SRGB: PbrRole[] = ['color', 'emissive'];

const loadSet = async (maps: PbrMaps, base: string, opt: PbrOptions): Promise<PbrProps> => {
  const loader = new THREE.TextureLoader();
  const [rx, ry] = Array.isArray(opt.repeat) ? opt.repeat : [opt.repeat ?? 1, opt.repeat ?? 1];
  const entries = await Promise.all(
    (Object.entries(maps) as [PbrRole, string][]).map(async ([role, file]) => {
      const tex = await loader.loadAsync(assetUrl(base + file));
      tex.colorSpace = SRGB.includes(role) ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(rx, ry);
      tex.rotation = THREE.MathUtils.degToRad(opt.rotation ?? 0);
      tex.anisotropy = 8;
      return [role, tex] as const;
    }),
  );
  const t = Object.fromEntries(entries) as Partial<Record<PbrRole, THREE.Texture>>;
  const out: PbrProps = {};
  if (t.color) out.map = t.color;
  if (t.normal) {
    out.normalMap = t.normal;
    out.normalScale = new THREE.Vector2(opt.normalScale ?? 1, opt.normalScale ?? 1);
  }
  // three reads AO from R, roughness from G and metalness from B: an ARM map fills all three.
  if (t.arm) {
    out.aoMap = t.arm;
    out.roughnessMap = t.arm;
    out.metalnessMap = t.arm;
  }
  if (t.ao) out.aoMap = t.ao;
  if (t.roughness) out.roughnessMap = t.roughness;
  if (t.metalness) out.metalnessMap = t.metalness;
  if (out.roughnessMap) out.roughness = 1; // maps are multiplied by the scalar: let the map decide
  if (t.metalness || t.arm) out.metalness = 1;
  if (t.displacement && opt.displacementScale) {
    out.displacementMap = t.displacement;
    out.displacementScale = opt.displacementScale;
  }
  if (t.alpha) {
    out.alphaMap = t.alpha;
    out.transparent = true;
  }
  if (t.emissive) {
    out.emissiveMap = t.emissive;
    out.emissive = new THREE.Color('#ffffff');
  }
  return out;
};

// Material props for <meshStandardMaterial {...pbr} />; null until loaded (the frame is held meanwhile).
export const usePbr = (source: {dir: string} | {maps: PbrMaps}, opt: PbrOptions = {}): PbrProps | null => {
  const key = `pbr:${JSON.stringify(source)}:${JSON.stringify(opt)}`;
  const label = 'dir' in source ? source.dir : Object.values(source.maps)[0] ?? 'pbr maps';
  return useLoaded(
    key,
    async () => {
      if ('maps' in source) return loadSet(source.maps, '', opt);
      const dir = source.dir.replace(/\/+$/, '') + '/';
      const meta = await loadJson<MaterialJson>(dir + 'material.json');
      return loadSet(meta.maps, dir, opt);
    },
    label,
  );
};

export type PbrMaterialProps = Omit<MeshStandardMaterialProps, 'ref'> &
  PbrOptions & ({dir: string; maps?: undefined} | {maps: PbrMaps; dir?: undefined});

// Drop-in material: your own props (color tint, envMapIntensity, side) win over the maps' defaults.
export const PbrMaterial: React.FC<PbrMaterialProps> = ({dir, maps, repeat, rotation, normalScale, displacementScale, ...rest}) => {
  const pbr = usePbr(dir !== undefined ? {dir} : {maps: maps as PbrMaps}, {repeat, rotation, normalScale, displacementScale});
  // A material compiled without maps keeps that shader when maps are assigned later, so build a
  // fresh material once they arrive (the key) instead of patching the placeholder.
  return <meshStandardMaterial key={pbr ? 'maps' : 'pending'} {...(pbr ?? {})} {...rest} />;
};
