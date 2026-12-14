# Dashboard brand artwork

`src/assets/goblin-emblem-v1.png` is the active transparent, 1254×1254 flat 2D goblin mascot, generated with the built-in `image_gen` tool on 2026-12-13. The user rejected the earlier realistic sculpted head; this simpler character replaces it in both the sidebar and Quick Check card.

The same source supplies the Windows app/build icon (`goblin.ico`), source-window icon (`src/goblin.ico`), website favicon (`docs/img/goblin.ico`) and website artwork (`docs/img/goblin-flat.png`). Each ICO includes 16, 24, 32, 48, 64, 128 and 256 pixel sizes. Website header, hero, footer, Open Graph, Twitter and structured-data image references use the flat mascot. These are deterministic format/size exports of the existing artwork, not new generated variants.

The PNG is bundled locally through `build.bat`; the app never fetches artwork from the network. A text fallback is used if the file is unavailable. UI surfaces, icons, measured charts and meters remain drawn locally with native widgets/Pillow.

## Wordmark and screenshot follow-up — 2026-12-14

The sidebar, website header and footer pair the existing flat mascot with a small “Maintenance” line and a stronger “Goblin” wordmark. No replacement character was generated. The Windows root is constructed with the bundled ICO and an application-owned taskbar identity instead of the toolkit's defaults.

`docs/img/dashboard-preview.png` and `docs/img/history-preview.png` are unmodified Windows Computer Use captures of a rebuilt v0.3.0 test executable before the final progress/UAC polish. Both show Simulation mode and isolated application data. The History example is an actual six-task simulated session; no genuine history or diagnostic identifiers are included. Website captions retain simulation labels alongside the v0.3.0 release download. Older `ui1.png` and `ui2.png` remain available but are no longer the homepage gallery.

## Generation prompt

Use case: illustration-story. Asset type: a single flat 2D mascot illustration for Maintenance Goblin, a modern desktop utility dashboard. Create an entirely new, charming little goblin head with a playful indie-software character design. Simple squat rounded face, two big pointed ears, three tiny geometric hair tufts, small solid charcoal pill-shaped eyes with NO whites or shine, one gently raised eyebrow, a tiny crooked smile with one little off-white fang. The nose is only a tiny simple mark, never a modeled human nose. Friendly, slightly mischievous, compact and iconic. Flat vector-like illustration, confident clean dark forest outline with softly rounded joins, large simple shapes, a restrained sage/mint/charcoal palette, at most one flat darker-green shape for depth. Centered front view, head only, no shoulders, body, accessories or surrounding badge. Professional, distinctive, warm, readable at 40 pixels; more a clever app mascot than a fantasy portrait. Fill about 80 percent of a square canvas. Genuinely transparent background, clean alpha edges, no text or lettering, no ground or backdrop. Strictly NO realism, 3D, sculpture, ceramic, skin texture, pores, gradients, lighting effects, highlights, glossy eyes, detailed hair, giant human nose, human facial anatomy or photorealistic rendering. One mascot only, not a sheet of variations.
