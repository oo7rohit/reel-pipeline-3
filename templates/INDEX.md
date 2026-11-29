# Nodes: {{TITLE}}

`rp3 status` shows live progress; `rp3 pack <id>` bundles files for external chats; `pipe3 inspect <id>` extracts stills and temporal strips.

| # | Node | Kind | What | Needs | Route |
|---|---|---|---|---|---|
| 1 | [`setup.remotion`](setup.remotion/prompt.md) | setup | Project + v3 kit | – | claude-code |
| 2 | [`setup.world`](setup.world/prompt.md) | setup_world | Shared world + poses | setup.remotion | claude-code |
