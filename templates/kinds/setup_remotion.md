<!--
Kind: setup (`setup.remotion`). Paste into section 9 of prompt.md.
Copies `$SKILL/kit/remotion/` into `remotion/` and verifies TypeScript + beats + motion selftest.
-->
Build/finalize the Remotion 4 project (`remotion/`) from `$SKILL/kit/remotion/`:

1. **Scaffold from `$SKILL/kit/remotion/`:** Copy `package.json`, `tsconfig.json` (`strict: true`, `allowImportingTsExtensions: true`, `noEmit: true`), `remotion.config.ts`, and `src/` (`index.ts`, `Root.tsx`, `lib/beats.ts`, `lib/vo.ts`, `lib/tokens.ts`, `lib/fonts.ts`, `lib/preview.ts`, `lib/motion2d.ts`, `lib/events.ts`, `lib/beats.test.ts`, `lib/motion2d.test.ts`, `kit/three-canvas.tsx`, `kit/finish.tsx`, `kit/camera2d.tsx`, `kit/TactileUI.tsx`, `kit/KineticType.tsx`, `kit/Stage.tsx`, `kit/motion/*`, `kit/realism/*`, `kit/assets/*`, `previews/Kit.entry.tsx`). Add `d3-scale`/`d3-shape`/`d3-geo` if any `dataviz` node exists.
2. **Sync data & adapt entrypoints:** Run `npm run sync-data` (copies `../shared/style_tokens.json` and `../assets/vo/beats.json` into `src/lib/`), adjust `src/lib/fonts.ts` (`@remotion/google-fonts`) if the locked style pack swaps font families, and customize `src/previews/Kit.entry.tsx` if needed.
   - Character on (`film_rules.md` has a `Channel character` section): also `cp -R ../../characters/mascot/src/mascot remotion/src/mascot` from the reel folder. Copy it unchanged.
3. **Verify:**
   - `npm run typecheck` (`tsc --noEmit` clean).
   - `npm test` (`beats.test.ts`, `motion2d.test.ts`, and `kit/motion/selftest.ts` all pass).
   - Render `KitPreview` (`src/previews/Kit.entry.tsx`) showing locked palette tokens, `TactileUI`, `KineticHook` + `TieredCaptions`, UI-safe core (`x 80–940, y 240–1260`), and a lit spinning `Stage` 3D test mesh with `Shutter` blur.
