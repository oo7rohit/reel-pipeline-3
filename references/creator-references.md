# Creator references and real footage

Two rules from the *Absolute Hot* reel (2026-12-04). The creator supplied reference Shorts with specific mechanics (boxed stat callouts, collider starburst, micro-timescale ruler, accelerator ring, alternating milestone flags). The film kept only generic versions and used none of the real footage those channels rely on. The creator had to point this out after the build.

## 1. A reference is a spec to copy, not a mood

When the creator gives reference videos or names mechanics, **copy those mechanics literally** and adapt only colour and type to the locked style.

- **Intake (`start`/`discover`):** download the videos and extract frames (contact sheets plus close-up keyframes of each named mechanic). Write `assets/reference/<name>/README.md`: one line per mechanic the creator named, in the creator's words, plus what you can see (layout, proportions, box colours, shadow style, where it sits, how it moves).
- **Plan:** write `pipeline/REFERENCE_MAP.md`: `mechanic → reference frame → node → how it is copied`. Every mechanic the creator named maps to a node, or is listed as **not used, with the reason**, and the creator is told at plan approval. Silently dropping one is a defect.
- **Style frames:** the hero-beat style frames must already show the creator's named mechanics (for example the boxed callout, the ring, the ruler). If a style pack conflicts with a reference's look, **ask which wins**; do not quietly choose the pack.
- **Node prompts:** each node's `Required External Context` includes its reference sheets, and its brief says "copy: <mechanic>, as in <frame>". Do not tell builders to take "mechanics only, never the look"; that is how nothing got copied.
- **Review:** add a **Reference fidelity** check. Put the reference still beside the node still and mark each mapped mechanic present or absent. Absent means `REVISE`.

## 2. Use real footage where it beats a drawing

Strong explainers (Cleo Abram's Shorts, for example) cut to real footage and photos at the moments where the real thing is the proof: a real collider tunnel, a real detector event, real Sun imagery, a real telescope image, a real experiment. Code-drawn worlds alone feel flat.

- **Discover:** for every act, ask "is there a real photo or video that makes this moment land harder than an illustration?" List candidates in `DISCOVERY.md` with the source and licence.
- **Target:** a few moments per reel (roughly one every two or three acts), 1–3 s each. Not constant, not a slideshow. Real footage is the cutaway, the drawn world is the spine.
- **Sources (free, verified licence only):** agency and lab media libraries (NASA, ESA, CERN, NOAA and similar), Wikimedia Commons, Pexels, Pixabay, creator-supplied clips. Record each in `assets/LICENSES.md` and credit it in the caption file. If nothing licensed can be found, mark `[[SOURCE NEEDED]]` and keep the drawn version; never fake or watermark-strip footage.
- **Use:** inside the circular lens, as a framed card, or as a full-bleed beat. Plan it as a `stock` node, composite with `<OffthreadVideo>`, grade it toward the act's theme hue, keep the heat gauge and captions on top, and crossfade in/out through the world.
- **Review:** the mute test should show at least one real-world proof moment in the reel; if none exists, say why in the review.
