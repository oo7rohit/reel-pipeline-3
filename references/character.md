# Optional: the channel character

A code-drawn presenter that appears for a second or so when the viewer should **listen** more than look. The model is Cleo Abram's shorts: their own face, very rarely. In the one reel measured (71 s) it was on screen three times, about 2.4 s in total.

## 1. Opt-in

**Off unless the creator asks** ("with the character", "use the mascot", or the same through `revise`). When off, ignore this file and delete the character sections from `PLAN.md` and `film_rules.md`.

The source is `characters/mascot/` at the project root (the folder that holds `productions/`). Its `README.md` lists how to edit it. If the folder is missing, say so; don't draw a substitute.

"On" means the character is available, not required. A reel where no line qualifies gets none, and you say why.

## 2. When to use it

A line qualifies only if **there is no better picture for it than someone saying it**:

| Moment | Example | Pose · expression |
|---|---|---|
| Opening claim with nothing to show yet | "Your iPhone could…" | `worried` · `worried`, or `idle` · `surprised` |
| The turn in the logic | "…already has that key." | `wait` · `serious` (with `focus`) |
| The answer runs out, or is uncertain | "…we don't know which came first." | `shrug` · `skeptical`, or `think` · `thinking` |
| Payoff or closing line | "…to expose them." | `point` · `happy` |
| Short filler with no picture | "But here's the catch." | `wait` · `neutral` |

**Never** over a mechanism, object, number, map, comparison, source label or any line the viewer needs to see happen. If a good picture exists, the picture wins. Don't weaken or cut a picture to make room.

### Budget

- At most **3 moments** per reel.
- Each **0.5–2 s**: a few words, cut on word boundaries. It can leave before the sentence ends.
- Total about **5 % of runtime** (about 4 s in an 80 s reel).
- Never two moments within 10 s of each other.

### The opening

A moment on Frame 0 replaces the picture hook, so choose deliberately: keep it **≤ 1 s**, start already in the pose with the claim in the caption, then cut hard to the hook picture. Frame 0 still needs motion and a readable contradiction. Whether an unfamiliar face helps or hurts the skip rate here is **untested**: tell the creator that in `DISCOVERY.md`, and record the result in `findings.md` after posting.

## 3. Staging

- **Full screen, chest-up**, at `PLACEMENT`. Never a small corner figure or a permanent bottom strip.
- **Hard cut in, hard cut out**, with a small punch-in (scale 1.045 → 1 over 8 frames). Already posed on its first frame; don't spring up from `idle`.
- **Background:** the act's own world or stage, dimmed and defocused, with nothing else animating for attention. Not a flat fill.
- **Captions** carry on unchanged in the pipeline's band (`y 1290–1470`).
- **Words:** the character speaks the existing voiceover. Never write or change lines for it.
- `focus` (blue lens lights and spins) is for the one line that matters most, at most once per reel.
- Same position and size every time, so it reads as one person returning.

## 4. Plan it

**`discover`:** after the pictures are picked (so the character never replaces the brainstorm), add to `DISCOVERY.md`:

| Time | Words | Why no picture serves this | Pose · expression |
|---|---|---|---|

Stop for approval with the rest of the discovery.

**`plan`:**
1. Fill `## Character moments` in `PLAN.md` with the approved rows plus frames from `pipe3 frames`.
2. Paste the filled `### Channel character` block from `templates/film_rules.md` into `film_rules.md`.
3. In `graph.yaml`: add `remotion/src/mascot/` files to `setup.remotion` outputs, and `remotion/src/steps/ActNN.mouth.json` to each act that has a moment.
4. In each such act's `prompt.md`: list `remotion/src/mascot/` under `Required External Context`, and paste the code in §5 with that act's real beats and frames.

## 5. Build it

**`setup.remotion`:** copy the character into the reel, so a later redesign doesn't change old reels. From the reel folder:

```bash
cp -R ../../characters/mascot/src/mascot remotion/src/mascot
```

**Act node, lip sync.** One mouth track per moment, from the reel's own voiceover. `START` and `END` are seconds (frame / 30):

```bash
ffmpeg -y -i assets/vo/vo_source.* -ac 1 -c:a pcm_s16le assets/vo/vo16.wav
python3 ../../characters/mascot/tools/envelope.py assets/vo/vo16.wav one.json --start START --end END
```

Save them together in `remotion/src/steps/ActNN.mouth.json` as `{"turn": [..], "close": [..]}`. Re-run if the voiceover or timing changes.

**Act node, the shot.** Frames are absolute voiceover frames, so subtract the act's `from` if the step renders on a local clock.

```tsx
import React from 'react';
import {AbsoluteFill, interpolate} from 'remotion';
import {Mascot} from '../mascot/Mascot';
import type {MascotProps} from '../mascot/Mascot';
import {PLACEMENT} from '../mascot/look';

/** `fr` = current VO frame. Renders nothing outside [from, to). */
export const CharacterMoment: React.FC<{
  fr: number;
  from: number;
  to: number;
  mouth: number[];
  pose: MascotProps['pose'];
  expression: MascotProps['expression'];
  focus?: boolean;
  children?: React.ReactNode; // the dimmed world behind
}> = ({fr, from, to, mouth, pose, expression, focus, children}) => {
  if (fr < from || fr >= to) return null;
  const local = fr - from;
  const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
  return (
    <AbsoluteFill style={{background: '#222026'}}>
      <AbsoluteFill style={{filter: 'blur(14px) brightness(0.35)'}}>{children}</AbsoluteFill>
      <AbsoluteFill
        style={{
          transform: `scale(${interpolate(local, [0, 8], [1.045, 1], clamp)})`,
          transformOrigin: '50% 40%',
        }}
      >
        <Mascot
          {...PLACEMENT}
          pose={pose}
          expression={expression}
          mouthOpen={mouth[Math.min(local, mouth.length - 1)]}
          focus={focus ? interpolate(local, [4, 20], [0, 1], clamp) : 0}
        />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
```

Place it **last** in the act so it sits above the world: `from={wordFrame('b07', 'already')}`, `to={wordsOfBeat('b07').at(-1)!.endFrame + 3}`. End on the last spoken word, not `beatEnd`: a beat runs on through the pause after it, which would leave the character standing there. `Mascot` reads Remotion's own frame for blinks and breathing; pass `mouth`, never `speaking`, in a real reel.

Add a `cut` entry to the act's `EVENTS[]` at `from` if the reel's sound palette has a soft cut or tick. No other sound.

**Changing the character for one reel:** use `poseOverride` / `faceOverride`. Don't edit the copied rig. A change meant for every future reel goes into `characters/mascot/` (the creator's call).

## 6. Check it

- Moments match the approved table, within the budget.
- Lips move on the words and rest in pauses (play the clip; a still can't show this).
- Face in the UI-safe core, hands clear of the caption band, nothing cropped (`wait` and `shrug` reach furthest).
- The character is not on screen while something needs to be watched.
- A character moment under 2 s with moving lips, blink and punch-in is enough: don't add background clutter around it.
