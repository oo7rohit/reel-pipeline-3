<!--
Kind: stock (`setup.sourcing`, AI, route claude-code).
-->
Produces: files in `assets/stock/<ID>/` & `assets/archival/<ID>/`, `assets/LICENSES.md`, `assets/SOURCES.md`, `assets/contact_sheet.png`.

- Free verified licences only (Pexels, Pixabay, Wikimedia Commons CC0/CC-BY/CC-BY-SA/PD, NASA/gov PD, Freesound CC0/CC-BY). Never rip unlicensed broadcaster/YouTube clips.
- Confirm real identity on the source page (exact place, device, year) before labelling. Resolution >= 1080×1920 after 9:16 crop.
- Log every file (path, URL, author, licence, attribution, SHA-256) in `assets/LICENSES.md` and every stat/fact in `assets/SOURCES.md`. Build `assets/contact_sheet.png` via `pipe3 board`.
