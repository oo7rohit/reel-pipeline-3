<!--
Kind: ai_video (node sNN.clip, human, route creator).
-->
Generate an atmospheric/transition clip in your AI video generator (`9:16`, highest resolution, audio off, **zero watermark, zero text/logos, never standing in for a factual named object/model/person**).

- **Start / End frames:** `{{ai/sNN/start_frame.png}}` → `{{ai/sNN/end_frame.png}}` (note `{{sNN.conform}}` handles speed-ramping and dissolve into the next shot).
- **Prompt:** `{{camera move first, concrete subject, lighting, no text, no watermark}}`
- **Deliver:** Save best clean take to `ai/{{sNN}}/take.mp4` and run `pipe3 check {{NODE}}`.
