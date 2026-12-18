// <HdriEnvironment>: light and reflections from a real photographed environment (.hdr or .exr),
// the fastest way to make metal, glass and plastic read as real. Pass it to <Stage hdri={...}>,
// which then uses it instead of the procedural gradient dome; or place it in any ThreeCanvas.
//
//   <Stage hdri={{src: 'assets/hdri/studio_small_09/studio_small_09_2k.hdr', intensity: 0.9, rotation: 40}} ...>
//
// By default the HDRI only lights and reflects: the Stage's own ground, fog and palette stay the
// background, so the film keeps its locked look. `background: true` shows the photo itself
// (use `blur` 0.3–0.8 to keep it soft behind a hero).
import React, {useEffect, useMemo} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {HDRLoader} from 'three/examples/jsm/loaders/HDRLoader.js';
import {EXRLoader} from 'three/examples/jsm/loaders/EXRLoader.js';
import {assetUrl, useLoaded} from './load';

export type HdriSpec = {
  src: string; // public path to .hdr or .exr (1k–2k is plenty for lighting)
  intensity?: number; // scene.environmentIntensity, default 1
  rotation?: number; // degrees about the vertical axis: turns where the key light comes from
  background?: boolean; // show the photo behind the scene, default false
  blur?: number; // background blur 0..1
  backgroundIntensity?: number;
};

export const useHdriTexture = (src: string): THREE.DataTexture | null =>
  useLoaded(
    `hdri:${src}`,
    async () => {
      const loader = src.toLowerCase().endsWith('.exr') ? new EXRLoader() : new HDRLoader();
      const tex = await loader.loadAsync(assetUrl(src));
      tex.mapping = THREE.EquirectangularReflectionMapping;
      return tex;
    },
    src,
  );

export const HdriEnvironment: React.FC<HdriSpec> = ({
  src,
  intensity = 1,
  rotation = 0,
  background = false,
  blur = 0,
  backgroundIntensity = 1,
}) => {
  const tex = useHdriTexture(src);
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);

  const env = useMemo(() => {
    if (!tex) return null;
    const pm = new THREE.PMREMGenerator(gl);
    const rt = pm.fromEquirectangular(tex);
    pm.dispose();
    return rt;
  }, [tex, gl]);
  useEffect(() => () => env?.dispose(), [env]);

  // Applied during render (like the kit's camera poses) so the very first drawn frame has it.
  if (env) {
    const rad = THREE.MathUtils.degToRad(rotation);
    scene.environment = env.texture;
    scene.environmentIntensity = intensity;
    scene.environmentRotation.set(0, rad, 0);
    if (background && tex) {
      scene.background = tex;
      scene.backgroundBlurriness = blur;
      scene.backgroundIntensity = backgroundIntensity;
      scene.backgroundRotation.set(0, rad, 0);
    }
  }
  useEffect(
    () => () => {
      scene.environment = null;
      if (background) scene.background = null;
    },
    [scene, background],
  );
  return null;
};
