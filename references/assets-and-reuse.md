# Real 3D Assets and Reuse Across Reels

Two ways to start a set piece from something that already works, instead of modelling it from primitives every time:

1. **Reuse** a component or asset an earlier reel built (`pipe3 lib`, backed by the asset library).
2. **Fetch** a real CC0 model, HDRI or scanned surface (`pipe3 assets`, Poly Haven and ambientCG).

Why this exists: four reels each built their own `Phone.tsx` from scratch, and the props the creator rejected (a flat disc, a flat sheet, a cube satellite) were all primitives drawn in code. A real model or a scanned surface starts at a fidelity that code primitives reach only after hours of modelling.

## 1. Order of preference for a set piece

For every set piece in `SCENES.md`, before anyone builds it:

1. **`pipe3 lib search <words>`**: an earlier reel's component or asset. Look at its preview (`pipe3 lib show <id>`, `abs_thumbnail`). If it fits the approved look, `pipe3 lib use <id>` and restyle it through its props.
2. **`pipe3 assets search <words> --type models|hdris|textures`**: a CC0 model (real objects: furniture, tools, vehicles, buildings, food, plants), an HDRI (light and reflections), or a PBR surface (wood, metal, concrete, fabric) for your own geometry. Open the page link and look at it before fetching.
3. **Port already-coded 3D from the source repos in §2a**: a prop, environment or effect someone has already modelled, lit and animated in code. Port the geometry, materials or shader technique into the kit instead of starting from primitives.
4. **Build it in code** (kit `motion/`, `realism/`, bevels and procedural maps). This is still right for abstract or invented things: signal paths, cutaways, UI, diagrams, glowing systems, anything no photo exists of.

A fetched model is a starting point, not a free pass: it must still match the approved frame's scale, light and palette, and sit *in* the world (`planning.md` §2a: a set piece belongs in the world, not on top of it). Recolour with `<Model material={...}>`, light it with the reel's Stage, and frame it with the reel's camera.

Write the choice in `SCENES.md` per scene: `Source: lib phone-device@3f2a… | polyhaven ArmChair_01 1k | cpp-3d-styles night-shift/01 beacon | new`.

## 2. Fetching CC0 assets (`pipe3 assets`)

```sh
pipe3 assets search armchair --type models            # Poly Haven models, with real dimensions
pipe3 assets search "brushed metal" --type textures   # Poly Haven + ambientCG surfaces
pipe3 assets search studio --type hdris
pipe3 assets get ArmChair_01 --dry-run                # files and sizes, nothing downloaded
pipe3 assets get ArmChair_01                          # 1k by default; --res 2k for close-ups
pipe3 assets get Metal063 --source ambientcg
pipe3 assets list
```

- Files land in `remotion/public/assets/<models|hdri|textures>/<id>/`, with `asset.json` (source, licence, dimensions), and for textures `material.json` (map roles).
- Every fetch is logged in `assets/ASSETS.json` and `assets/LICENSES.md` (CC0: no attribution required).
- With an asset library configured, `get` copies the asset from the library when it is already there (no download), and registers new downloads so the next reel finds them.
- Ask the creator before the first download in a session (name, source, size from `--dry-run`).
- Resolution: `1k` for anything smaller than a third of the frame, `2k` for close-ups, `4k` only for a full-frame macro shot. HDRIs: `1k` lights a scene well; `2k` if the photo is shown as background.
- **Other sources** (Sketchfab, Fab, a Blender export of your own): only with a licence you can name. CC0 and CC-BY are fine (CC-BY needs the author credited in `LICENSES.md` and the caption). **Never NC (non-commercial), ND, "editorial" or unknown-licence assets.** Put them under `remotion/public/assets/models/<name>/` and log them by hand.

## 2a. Code sources to reuse (already-built 3D, port into the kit)

Repos whose props, worlds and effects are already written in code. Search them before modelling something new, port only the piece you need, and keep the licence notice.

| Source | What is there | Licence | How to search |
|---|---|---|---|
| [petergpt/cpp-3d-styles](https://github.com/petergpt/cpp-3d-styles) (for example [Night Shift · 01 Borrowed Light](https://github.com/petergpt/cpp-3d-styles/blob/main/films/night-shift/film01/README.md)) | 630 six-second styles, each with the C++ that renders it, and 15 longer films split per shot. Night Shift 01 has an air ambulance airframe (`flight/airframe.h`), a runway beacon, runway and field lights, a town, Land Rovers, night fog and snow, and wet-ground light. | MIT: copy the copyright and permission notice into `assets/LICENSES.md` | `python3 styles.py find "<visual clues>"`, `styles.py code <n>`, `styles.py extract <n> <dir>` from the repo root; for films, each film's README shot list links the source folder per shot |

- The code is C++, not three.js: port the mesh construction, material values and shader maths into a kit component (`src/world/`), then light it with the reel's `Stage`. It is a starting point; it still needs the scene's approved frame.
- Fetch with `gh api repos/<owner>/<repo>/contents/<path>` or a shallow clone into the reel's `assets/reference/<name>/`, outside `remotion/src/`. Read the code before porting it.
- Register a ported component with `pipe3 lib register` so the next reel reuses the port, not the C++.
- **Or render it in C++ and composite (route `cpp`, like a Blender or Manim plate).** Each study's program is `main(<id> <width> <height> <first> <count>)` writing raw rgb24 frames to stdout, at any size. Copy its headers into the reel's `cpp/` folder with the MIT `LICENSE`, write `cpp/shot.cpp` (our scene, our camera, frame = reel frame at 30 fps), then:
  `clang++ -std=c++20 -O3 -fno-math-errno -ffp-contract=fast shot.cpp -o render`
  `./render <shot> 1080 1920 0 <frames> | ffmpeg -f rawvideo -pix_fmt rgb24 -s 1080x1920 -framerate 30 -i - -c:v libx264 -crf 14 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 remotion/public/plates/<shot>.mp4`
  Composite with `<OffthreadVideo src={staticFile('plates/<shot>.mp4')} />`; put headlines, labels and captions on top in Remotion. Export `EVENTS[]` from the same timing constants used in `shot.cpp`. The studies' own `run.sh` is fixed at 16:9, so call the binary directly.

## 3. Using them in the kit (`src/kit/assets/`)

```tsx
import {Model, PbrMaterial} from '../kit/assets';

<Stage hdri={{src: 'assets/hdri/studio_small_09/studio_small_09_1k.hdr', intensity: 0.9, rotation: 40}} ...>
  <Model src="assets/models/ArmChair_01/ArmChair_01_1k.gltf" fit={{height: 1.05}} position={[0, 0, -1]} />
  <mesh geometry={plank}><PbrMaterial dir="assets/textures/brown_planks_03" repeat={[2, 1]} /></mesh>
  <Model src="assets/models/robot/robot.glb" clip="Walk" time={fr / FPS} />
</Stage>
```

- **Frame-safe.** Each load holds the frame (`delayRender`) until the file is drawn; a missing file stops the render with its path. Never load assets with `useLoader`, `useGLTF` (drei) or a bare `GLTFLoader` in an effect: they can release a frame before the model is on screen.
- **Units are metres, Y up.** `fit` rescales one axis (`height`, `width`, `depth` or `max`); `anchor` (default `bottom`) seats the model on y = 0, centred, so `position` is where it stands.
- **Animation is a pure function of the frame:** `clip` + `time={fr / FPS}` (or any curve of `fr`). Never an `AnimationMixer.update(delta)` clock.
- **HDRI lights, the Stage still paints.** `<Stage hdri>` replaces the procedural gradient dome for lighting and reflections only; ground, fog and palette stay. `background: true` (with `blur`) shows the photo itself: use it only for realistic scenes whose approved frame shows a real place.
- **Restyle per instance:** `material={(m) => { (m as MeshStandardMaterial).color.set(C.accent); }}`, `envMapIntensity`, `hide={['Lid']}`. The loaded file is shared; each `<Model>` gets its own copy.
- Draco-compressed GLBs are not supported (no decoder in the kit). Re-export without Draco, or with meshopt (`gltf-transform meshopt in.glb out.glb`), which the kit loads.

## 4. Reusing work across reels (`pipe3 lib`)

The asset library (the `asset-library` skill) is one folder plus a database shared by every reel. Set it up once: `python3 ~/.claude/skills/asset-library/scripts/library.py init <folder>`, then write ``Root: `<folder>` `` in `~/.asset-library/profile.md`. Without it, `pipe3 assets` still works (no reuse), and `pipe3 lib` says how to set it up.

```sh
pipe3 lib search phone                  # what earlier reels built
pipe3 lib show phone-device             # versions, preview, where used, the creator's notes
pipe3 lib use phone-device              # copy it in (pinned to its newest version); @<version> for an older one
pipe3 lib register remotion/src/world/Phone.tsx --id phone-device --title "Phone" \
    --use "modelled phone; props: screen (ReactNode), tilt (deg), glow (0-1)" \
    --preview-entry PhonePreview --frame 40 --tags phone,device,hardware
pipe3 lib record --cut v1               # at delivery
```

**When to register** (after the node's review is done, or in `learn`): a component another reel could plausibly use. That means a real-world object or device, a reusable set or stage preset, a character, or a UI frame. Driven entirely by props (no reel-specific timing, words or beat frames inside), with its own preview entry in `src/previews/` that shows it alone at typical prop values. Don't register one-off act code.

What registering does: snapshots the component, every local file it imports, the `public/assets/` folders it loads, the kit and lib it was built with, and its preview entry; renders the preview as the library thumbnail; and re-renders it in a clean copy to prove the snapshot works. A failed validation means a missing file: add the import or asset and register again.

What `use` does: copies back only the component's own files and assets (the new reel's kit supplies the rest), refuses to overwrite a changed file without `--force`, and logs the pinned version in `pipeline/reuse.json`. If the kit has changed since, render the preview once to confirm it still looks right. Edits are fine: `record` marks the use as modified.

**At delivery** (`assembly`), `pipe3 lib record --cut <name>` records every reused component and library-registered asset the cut still contains, with its version. That keeps "where was this used" true for the next reel.

## 5. Planning and review hooks

- `plan` (Plan A): run the order in §1 for every new set piece *before* rendering its proof frame. A reused or fetched piece still needs its approved frame.
- `setup.world`: `pipe3 lib use` and `pipe3 assets get` the pieces the plan named, then build only what is new. List them in `interfaces.md` with their props.
- `review`: a fetched model that ignores the reel's light, scale or palette fails **Look-Bar** and **Approved-frame fidelity** like any other prop. A procedural primitive standing in for a real-world object the creator will recognise (a chair, a phone, a car) is a `REVISE` unless the style pack calls for it.
