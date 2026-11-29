<!--
Kind: dataviz (d3 + React SVG inside `<CameraHtml>`/`<Camera>` + `TactileUI` + `motion2d` springs).
-->
Build `remotion/src/steps/{{ACT}}.tsx`, `remotion/src/steps/{{ACT}}.events.ts`, and `remotion/src/previews/{{ACT}}.entry.tsx`, rendering `renders/remotion/{{act}}.mov` (`1080×1920`, `30 fps`, length `{{N}}` frames).

- **Honest sourced data only:** Every figure traces to `assets/SOURCES.md` or the verified table below (`[[SOURCE NEEDED]]` if unverified; zero invented "illustrative" stats). Show unit on every axis/value and a subtle source line inside the safe core.
- **Tactile & full-bleed:** Wrap in `<StudioBackdrop>` + `<CameraHtml>` or `<Camera>` (`src/kit/camera2d.tsx`) rather than bare flat `#0B0F17` void. Reveal axes → staggered bars/curves (`stagger2d`, `SignalPath`/`drawPath`) → spring-popped hero counter (`countUp`) held readable ≥ 1.2 s.
- **Export `EVENTS[]`:** Emit ticks/pops/peak hits in `{{ACT}}.events.ts`.
- **Render & Inspect:**
  ```sh
  npx remotion render src/index.ts {{ACT}}Preview ../renders/remotion/{{act}}.mov --codec=prores --prores-profile=hq
  pipe3 check {{NODE}} && pipe3 inspect {{NODE}} && pipe3 motion {{NODE}}
  ```

Data table:
{{Label | Value | Unit | Source}}
