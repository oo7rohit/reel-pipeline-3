# Visual Style Packs

A style pack defines **how space, materials, lighting, typography, and motion speak** across the entire reel. Choose the style for the brief during `discover` and validate it with rendered pixels during `style`.

**Never reuse an earlier reel's look by habit.** Each pack below captures the craft bar of a distinct visual genre (`speedy_devv` tactile UI/cutaways, `charles.zhengg` luminous/realistic 3D, Vox editorial collage, handmade 2D).

| Pack | Best For | Signature | Typical Failure | File |
|---|---|---|---|---|
| **Tactile UI & Kinetic Cutaway** (`@speedy_devv`) | Software, consumer tech, phones, Everyday X-ray mechanisms, rapid hooks | `TactileUI` (`StudioBackdrop`, `GlassCard`, `DeviceFrame`, `LeaderPin`, `SignalPath`), crisp `spring2d`, bold integrated kinetic type, 2.5D `<CameraHtml>`/`<Camera>` parallax | Flat wireframe boxes on solid black; CapCut-only bottom text with static slides | [tactile-ui.md](tactile-ui.md) |
| **Luminous 3D** (`@charles.zhengg`) | Networks, chips, signals, physics, infrastructure, micro-to-macro journeys | Shared `Stage` gradient horizon + fog, emissive accents lighting physical PBR surfaces, `Shutter` motion blur, soft DOF + near bokeh | Bare primitives floating in pitch-black void; dead bottom third; glow that lights nothing | [luminous-3d.md](luminous-3d.md) |
| **Realistic 3D** (`@charles.zhengg`) | Physical machines, vehicles, outdoor environments, materials | Real metre scale, beveled edges, surface roughness/wear variation, sky PMREM + shadow stability, `AgX` tone mapping | Plastic single-roughness shaders; sliding contacts; weightless linear cameras | [realistic-3d.md](realistic-3d.md) |
| **Editorial Collage** | History, investigations, money, supply chains, geopolitics | Torn paper edges, halftone photos, desk drop shadows, marker underlines/circles, 12 fps tactile placement | Static PowerPoint slideshow of clean rectangles with crossfades | [editorial-collage.md](editorial-collage.md) |
| **Handmade 2D** | Analogies, human stories, playful concepts | Procedural canvas paper grain, irregular ink lines, line boil on twos, layered paper shadows, single light direction | A grain overlay slapped on sterile SVG shapes | [handmade-2d.md](handmade-2d.md) |

## Locking the Look (`style` mode)

1. Pick **2–3 genuinely different packs** (or custom briefs) for the hero beat—never two palettes of the same layout.
2. Render each candidate at `1080×1920` (and `270×480` thumbnail) in `reports/style_frames/` using actual `kit/` code.
3. Compare side by side via `pipe3 board`: check Frame-0 scroll-stop contrast, color role clarity (one hot accent for what the viewer tracks), full-bleed density, and phone legibility before locking `shared/style_tokens.json` and planning Acts.
