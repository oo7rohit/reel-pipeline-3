// <Model>: a glTF/GLB file (Poly Haven, Sketchfab CC0/CC-BY, Blender export) placed in the scene,
// scaled to real size and seated on the ground, with frame-pure animation clips.
//
//   <Model src="assets/models/ArmChair_01/ArmChair_01_1k.gltf" fit={{height: 1.05}} position={[0, 0, -1]} />
//   <Model src="assets/models/robot/robot.glb" clip="Walk" time={fr / FPS} />
//
// Scene units are metres (Poly Haven and Blender exports already are). `fit` rescales one axis to
// a size you choose; `anchor` puts the model's base on y = 0, centred on x/z, so placement is
// just `position`. Animation never uses a clock: `time` (seconds) is set on the mixer every frame.
import React, {useMemo} from 'react';
import * as THREE from 'three';
import type {GroupProps} from '@react-three/fiber';
import {GLTFLoader, type GLTF} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import {clone as cloneSkinned} from 'three/examples/jsm/utils/SkeletonUtils.js';
import {assetUrl, useLoaded} from './load';

const makeLoader = () => {
  const l = new GLTFLoader();
  l.setMeshoptDecoder(MeshoptDecoder);
  return l;
};

// Raw glTF (shared, never mutate it): use <Model> to place copies.
export const useGltf = (src: string): GLTF | null =>
  useLoaded(`gltf:${src}`, () => makeLoader().loadAsync(assetUrl(src)), src);

// Size of an object's bounds in metres, at its bind pose.
export const measure = (obj: THREE.Object3D): THREE.Vector3 => new THREE.Box3().setFromObject(obj).getSize(new THREE.Vector3());

export type Fit = {height?: number; width?: number; depth?: number; max?: number};
export type Anchor = 'bottom' | 'center' | 'none';

export type ModelProps = Omit<GroupProps, 'children'> & {
  src: string;
  fit?: Fit; // one axis, in metres: height (y), width (x), depth (z) or max (largest side)
  anchor?: Anchor; // default 'bottom'
  clip?: string | number; // animation clip name or index
  time?: number; // seconds into the clip (e.g. fr / FPS); pure function of the frame
  loop?: boolean; // default true; false holds the clip's last pose
  castShadow?: boolean;
  receiveShadow?: boolean;
  envMapIntensity?: number;
  hide?: string[]; // node names to hide (a lid, a base plate)
  // Restyle per instance: return a new material or edit the copy you are given.
  material?: (m: THREE.Material, mesh: THREE.Mesh) => THREE.Material | void;
};

const fitScale = (size: THREE.Vector3, fit?: Fit): number => {
  if (!fit) return 1;
  const pick: [number, number] | null =
    fit.height !== undefined ? [size.y, fit.height]
    : fit.width !== undefined ? [size.x, fit.width]
    : fit.depth !== undefined ? [size.z, fit.depth]
    : fit.max !== undefined ? [Math.max(size.x, size.y, size.z), fit.max]
    : null;
  return pick && pick[0] > 0 ? pick[1] / pick[0] : 1;
};

export const Model: React.FC<ModelProps> = ({
  src,
  fit,
  anchor = 'bottom',
  clip,
  time = 0,
  loop = true,
  castShadow = true,
  receiveShadow = true,
  envMapIntensity,
  hide,
  material,
  ...group
}) => {
  const gltf = useGltf(src);
  const fitKey = JSON.stringify(fit ?? null);
  const hideKey = (hide ?? []).join('|');

  const inst = useMemo(() => {
    if (!gltf) return null;
    const root = cloneSkinned(gltf.scene);
    const restyle = Boolean(material) || envMapIntensity !== undefined;
    root.traverse((o) => {
      if (hide?.includes(o.name)) o.visible = false;
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      mesh.castShadow = castShadow;
      mesh.receiveShadow = receiveShadow;
      if (!restyle) return;
      const one = (m: THREE.Material) => {
        const copy = m.clone();
        if (envMapIntensity !== undefined && 'envMapIntensity' in copy) {
          (copy as THREE.MeshStandardMaterial).envMapIntensity = envMapIntensity;
        }
        return (material?.(copy, mesh) as THREE.Material | undefined) || copy;
      };
      mesh.material = Array.isArray(mesh.material) ? mesh.material.map(one) : one(mesh.material);
    });
    const box = new THREE.Box3().setFromObject(root);
    const centre = box.getCenter(new THREE.Vector3());
    if (anchor !== 'none') root.position.sub(new THREE.Vector3(centre.x, anchor === 'bottom' ? box.min.y : centre.y, centre.z));
    const holder = new THREE.Group();
    holder.scale.setScalar(fitScale(box.getSize(new THREE.Vector3()), fit));
    holder.add(root);

    let mixer: THREE.AnimationMixer | null = null;
    let action: THREE.AnimationAction | null = null;
    if (clip !== undefined) {
      const c = typeof clip === 'number' ? gltf.animations[clip] : THREE.AnimationClip.findByName(gltf.animations, clip);
      if (!c) {
        const names = gltf.animations.map((a) => a.name).join(', ') || 'none';
        throw new Error(`${src}: no animation clip ${JSON.stringify(clip)} (clips: ${names})`);
      }
      mixer = new THREE.AnimationMixer(root);
      action = mixer.clipAction(c);
      action.play();
    }
    return {holder, mixer, action};
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gltf, fitKey, anchor, clip, castShadow, receiveShadow, envMapIntensity, hideKey, material]);

  if (!inst) return null;
  if (inst.mixer && inst.action) {
    const dur = inst.action.getClip().duration;
    const t = Math.max(0, time);
    // setTime rewinds and replays from 0, so the pose depends only on `time`.
    inst.mixer.setTime(loop || dur <= 0 ? t % Math.max(dur, 1e-6) : Math.min(t, dur - 1e-4));
  }
  return (
    <group {...group}>
      <primitive object={inst.holder} />
    </group>
  );
};
