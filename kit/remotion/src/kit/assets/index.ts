// Real 3D assets in the kit: models, HDRI lighting and scanned PBR surfaces, loaded frame-safely
// from remotion/public/. Fetch CC0 files with `pipe3 assets get`; see README.md in this folder.
export {assetUrl, useLoaded, loadJson} from './load';
export {Model, useGltf, measure, type ModelProps, type Fit, type Anchor} from './Model';
export {HdriEnvironment, useHdriTexture, type HdriSpec} from './Hdri';
export {PbrMaterial, usePbr, type PbrMaps, type PbrRole, type PbrOptions, type PbrProps, type MaterialJson} from './Pbr';
