# kit/assets: real models, HDRI light and scanned surfaces

Load files from `remotion/public/` frame-safely (every load holds the frame until it is drawn).

| Export | Use |
|---|---|
| `<Model src fit anchor clip time material hide />` | glTF/GLB placed at real size (metres, Y up), seated on y = 0; `clip` + `time={fr / FPS}` for frame-pure animation |
| `<Stage hdri={{src, intensity, rotation, background, blur}}>` / `<HdriEnvironment>` | photographed light and reflections instead of the procedural dome |
| `<PbrMaterial dir repeat />` / `usePbr()` | scanned PBR maps (colour, normal, ARM or roughness/metalness/AO) on your own geometry |
| `useGltf`, `useHdriTexture`, `useLoaded`, `assetUrl`, `measure` | lower-level pieces |

Fetch CC0 files with `pipe3 assets search` / `pipe3 assets get`; rules in `references/assets-and-reuse.md`.
Never use drei's `useGLTF`/`useLoader` or a loader inside a plain effect: they can let a frame render before the model is on screen.
