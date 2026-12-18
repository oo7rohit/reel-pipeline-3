// Frame-safe loading for files under remotion/public/ (models, HDRIs, texture sets).
// Every load holds the frame with delayRender until the file has arrived AND the canvas has drawn
// it, so no render worker can capture a frame with a missing model or a black environment.
// A failed load stops the render with the file named (cancelRender), never a silent blank.
import {useEffect, useState} from 'react';
import {cancelRender, continueRender, delayRender, staticFile} from 'remotion';
import {useThree} from '@react-three/fiber';
import {settle} from '../three-canvas';

const pending = new Map<string, Promise<unknown>>();
const loaded = new Map<string, unknown>();

// 'assets/models/ArmChair_01/ArmChair_01_1k.gltf' -> served URL. Paths are relative to remotion/public/.
// Remote URLs work, but a render then depends on the network: fetch the file into public/ instead.
export const assetUrl = (src: string): string =>
  /^(https?:|data:|blob:)/.test(src) ? src : staticFile(src.replace(/^\/+/, ''));

// Folder of a public path, with a trailing slash ('' for a bare file name).
export const dirOf = (src: string): string => (src.includes('/') ? src.slice(0, src.lastIndexOf('/') + 1) : '');

// Load once per key for the whole render tab; every component asking for the same key shares it.
// Use inside a ThreeCanvas (Stage or the kit's ThreeCanvas).
export function useLoaded<T>(key: string, load: () => Promise<T>, label: string): T | null {
  const [value, setValue] = useState<T | null>(() => (loaded.has(key) ? (loaded.get(key) as T) : null));
  const advance = useThree((s) => s.advance);

  useEffect(() => {
    if (loaded.has(key)) {
      setValue(loaded.get(key) as T);
      return;
    }
    const handle = delayRender(`asset: ${label}`, {timeoutInMilliseconds: 120_000});
    let live = true;
    let p = pending.get(key) as Promise<T> | undefined;
    if (!p) {
      p = load();
      pending.set(key, p);
      p.then(
        (v) => loaded.set(key, v),
        () => pending.delete(key),
      );
    }
    p.then(
      (v) => {
        if (!live) {
          continueRender(handle);
          return;
        }
        setValue(v);
        settle(handle);
      },
      (err: unknown) => {
        const msg = err instanceof Error ? err.message : String(err);
        cancelRender(new Error(`Could not load ${label} (${key}): ${msg}. Is the file under remotion/public/?`));
      },
    );
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  // The canvas does not redraw on its own when a file arrives: draw it before the frame is released.
  useEffect(() => {
    if (value) advance(performance.now());
  }, [value, advance]);

  return value;
}

export const loadJson = async <T>(src: string): Promise<T> => {
  const res = await fetch(assetUrl(src));
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as T;
};
