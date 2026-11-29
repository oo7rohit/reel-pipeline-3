<!--
Kind: conform (AI, route claude-code).
-->
Write `ai/{{sNN}}/conform.json` (template: `$SKILL/templates/ai/conform.example.json`), crop out any generator corner marks if needed, apply speed-ramp + dissolve into the next frame, and run:
```sh
pipe3 conform ai/{{sNN}}/conform.json
pipe3 check {{NODE}} && pipe3 inspect {{NODE}} && pipe3 motion {{NODE}}
```
Check all four corners on extracted stills to confirm zero generator watermarks remain.
