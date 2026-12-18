# Style Pack: Realistic 3D

Suited to machines, vehicles, real-world places, and outdoor/indoor physical worlds where material truth and gravity sell the explanation.

## Visual Signature

- **Real metric scale & bevels:** Pick `1 scene unit = 1 metre` (or `1 cm`) before modeling; bevel all hard edges so specular highlights catch realistically.
- **Surface truth lives in roughness:** Vary albedo, roughness, and subtle normal detail via procedural noise (`realism/noise.ts`, `shade.ts` `weather()`): worn edges (`edges()`), dust on upward faces, grime near ground contact.
- **Sky-driven lighting & air:** For outdoor scenes use `realism/sky.ts` (`skyLight` Preetham sky + PMREM ground bounce + `sun.ts` texel-snapped shadow box) and height haze (`air()`). For interiors or Blender shots, prefer `AgX` tone mapping, raytraced soft shadows, and camera `dof`.
- **Real objects and surfaces first:** Recognisable objects come from CC0 models or the library (`<Model>`), surfaces from scans (`<PbrMaterial>`), interior light from a photographed HDRI (`<Stage hdri>`); see `references/assets-and-reuse.md`. Code-model only what no photo exists of.
- **Full-bleed world & foreground framing:** Keep near elements below eye level or off-focus along the frame edges so the world never cuts off into a black void.

## Motion Grammar

- **Weighted mass & contact locks:** Heavy bodies accelerate and decelerate smoothly (`easeInOut`, no snap bounce). Wheels rotate by `distance / radius`; planted feet/mounts never slide; secondary flexible parts lag behind their host.
- **Real camera lens & motion blur:** Use focal length moves (`setFocalLength`), dolly/crane tracks (`realism/camera.ts` or `motion/camera.ts`), and `Shutter` accumulation (`samples >= 4` on fast pans) or Blender `use_motion_blur`.
- **Block motion before offline rendering:** In Blender (`chat+harness`), verify camera blocking, anchors, and timing via `shot sNN preview` before full-res passes; never ship a static camera plate with tiny overlaid labels.
