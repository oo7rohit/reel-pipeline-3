# Directing: Discovery, Hook Mechanics, Acts, and Style Lock

Most reels fail in pre-production, not rendering. Going straight from `beats.json` to a literal node table yields textbook charts floating on flat black or slow establishing shots. Follow this directing sequence before writing node prompts. The two reels that worked (`lessons.md`) both came out of it.

## 1. Picture Discovery (`discover`)

1. **Study real references first.** If the topic involves a real device, software UI, hardware part, or process, inspect real photos/diagrams/screenshots so shapes, proportions, and interactions are authentic (`speedy_devv` builds capacitive touchscreens with real grid electrodes, glass bevels, and finger contact patches—never generic rectangles). If the user supplied a reference reel (`@speedy_devv`, `@charles.zhengg`, or another), dissect its pacing, framing, and transitions shot by shot.
2. **Brainstorm blind to tools.** Dispatch `picture-brainstormer` (or run a fresh prompt using `templates/prompts/discover.md`) seeing ONLY the script beats and user rules—zero mention of Remotion, three.js, Blender, or palettes. Generate 3 distinct lenses per beat (concrete cutaway, physical analogy/impossible scene, scale-shift journey).
3. **Pick with a second lens (Clarity · Surprise · Spectacle).** Grade every candidate against three tests:
   - **Mute test (Clarity):** With sound off and no captions, can a viewer infer *what causes what* from the action? If a beat needs a paragraph of labels to explain, the picture failed.
   - **Screenshot test (Surprise):** Is there a frame someone would pause or share? Literal textbook icons lose whenever a surprising physical metaphor or impossible cross-section is equally clear.
   - **Motion test (Spectacle):** Does the visual have moving parts, depth, light, and transformation—or is it one box drifting on empty dark space?
4. **Link beats with visual rhymes and scale bridges.** Instead of cutting to a clean slate every 3 seconds, connect consecutive beats through physical transformations (camera dives into the screen → layers peel apart in Z → signal wave turns into a 3D terrain → camera pulls back out).

## 2. Hook & Retention Engineering (0–10 s and Closing)

Grounded in the two reels that worked (`lessons.md`) and common retention patterns:

- **Frame 0 IS the subject + surprise.** Zero black frames, zero fade-ins, zero establishing scenery ("You're in a packed pub"). Frame 0 opens mid-action on the core object, physical contradiction, or surprising visual proof, with motion already happening within frames 0–6.
- **Kinetic Hook Claim by 0.5 s.** On Instagram Reels, pairing the spoken surprising claim with bold, word-by-word kinetic hook typography appearing within 0.0–0.5 s is how both Broken Glass and Absolute Hot open. Treat hook typography as an integrated visual element inside the composition (see `motion-craft.md`), not an afterthought caption bar.
- **3–10 s Escalation / Reaction Beat.** Follow the hook immediately with a short, concrete second beat ("Wait—how does plastic fail where skin works?") and a **visible escalation shift** (new scale, X-ray split, whip zoom, or contrast reveal) so viewers don't bleed out between 3 s and 10 s.
- **270×480 Phone-Readability Check.** Shrink Frame 0 and the cover frame to `270×480`: one unmistakable hero subject + readable hook phrase, high figure-ground contrast.
- **No mid-video recap.** A summary sentence before bonus material signals "the video is over" and triggers exits. Deliver the payoff and end cleanly on a callback or viewer stake.
- **Payoff traced explicitly.** Name the exact later beat/act that answers the hook's promise.

## 3. Group Beats into Continuous Acts

Many tiny isolated step nodes cause constant hard cuts to empty backgrounds. Broken Glass used 4 acts, Absolute Hot 8, each in one world. In `reel-pipeline-3`:

- **Group consecutive beats that share a physical space or mechanism into 3–5 continuous Acts** (`act01.hook`, `act02.zoom`, `act03.mechanism`, `act04.payoff`), built on one shared **`setup.world`** (`Stage`, materials, lighting rig, camera pose registry, shared 3D/2D components).
- **One continuous camera spine per Act.** Use speed-ramped camera moves (`rig()`, `orbit()`, `whip`, `<CameraHtml>`/`<Camera>` parallax) to travel between explanations instead of hard-cutting to blank slides.
- **Reserve standalone clips** (`Manim`, `Blender`, `AI video`, `stock`) strictly for moments that genuinely demand their superpower, and composite/bridge them cleanly into the Act's visual world (or use seamless motion cuts/dissolves).

## 4. Style Lock, Key-Frame Board & Animatic (`style` → `plan`)

Never commit 1,500+ frames to an unverified visual look or static pacing:

1. **Pick 2–3 genuinely different candidate style packs** from `styles/` based on the topic's nature (e.g., *Tactile UI / Physical Cutaway* vs *Luminous 3D* vs *Editorial Collage*—never simply two colour swaps of the same dark wireframe).
2. **Render real style frames in code (`style` mode).** Scaffold `remotion/` + `kit/` early and render the hero/hook beat in 2–3 distinct looks at `1080×1920`, plus `270×480` phone thumbnails. Assemble them side by side with `pipe3 board` and get the creator's pick.
3. **Scene proof frames, approved by the creator (mandatory, in `plan`).** Before any act node exists, render one real final-fidelity still per scene (`planning.md` §2a), show them on one numbered board, and get the creator's approve / change / drop / re-concept per scene. Written pictures in `DISCOVERY.md` are proposals, not approvals. Then inspect the progression as a comic strip for mute-test clarity and visual variety before polishing full animation and audio.
4. **Rough-shape animatic (when meaning lives in motion).** Approved stills alone cannot prove whether transformation timing, speed ramps, or cause-and-effect reads between beats. For complex kinetic sequences or 3D builds, render a cheap rough-geometry / placeholder-card animatic over `vo_full.wav` (or inspect a 2 fps sequence) to verify pacing and the mute test before tuning shaders, lighting, and SFX.

## 5. Optional Presenter (`face-on`) + CG Compositing

(For the drawn channel character rather than a filmed person, see `character.md`.)

When the reel features the creator filmed on camera (talking-head hook, studio window backdrop, or 3D/UI elements behind/around the presenter), plan the composite during `discover`/`plan` instead of trying to rescue phone footage in `assembly`:

- **Plan framing before filming:** A tight chest-up crop leaves only ~20% headroom above the skull, where tiny UI/3D mechanisms fail the mute test at phone size (`270×480`). Ask for a wider torso/waist shot with dedicated stage space, or cut full-frame to the mechanism while the voiceover continues.
- **Match lighting & color spill:** Never drop a dark CG space window onto a bright daylit room plate (or vice versa). Relight/grade the plate to match the CG world, and add subtle colored rim/wrap light from emissive CG onto hair and shoulders.
- **Lift CG blacks to the camera plate:** Measure the plate's darkest shadow pixel (often `35–48/255` in real camera footage); lift CG blacks to match instead of leaving crushed `2–4/255` CG blacks that scream green-screen. Add subtle matching film grain, compression softness, and glass haze when CG sits behind a window.
- **Protect hair-edge stability:** Segmentation mattes boil and break around hair over bright or high-contrast CG. Refine mattes temporally, keep high-contrast edges/bloom away from the hairline, and always check edges across a 1-second moving strip (`pipe3 inspect` / `sheet_temporal_1s.png`), never a single still.
- **No heavy 2D phone-footage zooms:** Pushing `2×+` in 2D onto 1080p/4K phone footage blurs the room and flattens the presenter into a paper cutout. Cut or whip-pan instead, or shoot wider originally.
- **Cut to eyes-on-lens & test one clip first:** Trim talking-head segments cleanly to eyes-on-lens (cover note-reading pauses with full-frame CG cutaways). Finish and compare **one** full-size composited clip beside an untouched camera frame before compositing the whole reel; keep clean hard cuts as the fallback if any composite fails.
