# Boss UFO and SLA Lightning: Integration Handoff

Updated 2026-11-30 for the World Arena 3D scoreboard. This change is browser-side and uses the existing `/scoreboard` state feed; it does not write scores or change ForcAD.

## Completed work

- Built a procedural BOSS saucer at 80% of the player ship scale, with a smooth metal hull, skull label, and a circular red beacon. The former panel/checker texture and the extra `CHECKER` label were removed from the UFO.
- Added a closed, smooth patrol route that reaches the left, right, near, and far areas of the visible arena. The saucer continuously rotates around its vertical axis and tilts gently, exposing its full 3D form during a match.
- Converted `boss-green.jpeg` into a blue lightning texture for positive SLA changes and `boss-red.jpeg` into a tighter red mask for negative changes. Both bolt colors are narrow; the red beam is slightly thinner. A strike takes 1.25 seconds to reach its target and all affected ships launch in the same frame.
- Added a `checker-impact` event when every bolt in a score batch has landed. The ranking, checker chronicle, and arena rank plates reveal their updated values after that event. Negative strikes start a six-second smoke trail after impact.
- Added circular, softly pulsing red top beacons to the BOSS, player ships, and distant fleet. Replaced EMBER's rectangular rim lights with small sphere lights.
- Raised the shared procedural hull panel texture to 2048 px and set the renderer/composer pixel ratio to support up to 3840×2160 physical pixels. The existing adaptive quality fallback remains for slow GPUs. Procedural ship geometry itself is resolution independent.
- Kept `?bossdemo=1` as a browser-only dummy data mode for repeated positive and negative SLA changes. It does not mutate server data.

## Source map

| File | Purpose |
| --- | --- |
| `platform/MekoDataCTF_Website/public/arena-ui/arena3d/boss.js` | Patrol, lightning texture masking, strike timing, impact event, and smoke. |
| `platform/MekoDataCTF_Website/public/arena-ui/arena3d/beacon.js` | Reusable spherical red lens and radial pulse. |
| `platform/MekoDataCTF_Website/public/arena-ui/arena3d/ships.js` | Procedural BOSS model, smooth boss hull, high-resolution panel texture, round EMBER lights. |
| `platform/MekoDataCTF_Website/public/arena-ui/arena3d/scene.js` | Boss and beacon integration, SLA event batching, rank-plate reveal, renderer resolution. |
| `platform/MekoDataCTF_Website/public/js/scoreboard-ui.js` | SLA delta detection and checker chronicle reveal. |
| `platform/MekoDataCTF_Website/public/js/arena.js` | Ranking reveal and local demo data. |
| `platform/MekoDataCTF_Website/views/scoreboard.ejs` | Script and style cache versions. |
| `platform/MekoDataCTF_Website/public/arena-ui/assets/boss-{green,red}.jpeg`, `boss-skull.avif` | Original lightning and skull source assets. |

## Event flow

1. `arena.js` receives a new score state and emits `arena-state`.
2. `scoreboard-ui.js` compares each team's SLA against the prior state, assigns event IDs, and publishes a `crypto-range:state` event with a `checker` batch.
3. `scene.js` starts all BOSS bolts in that batch at one timestamp.
4. `boss.js` grows each bolt toward its target over 1.25 seconds. At impact it shows the floating score; negative hits also start smoke. Once all hits in the batch land, it emits `checker-impact` with the batch ID.
5. The ranking, checker chronicle, and arena plates then reveal the new score. In the 2D fallback, the ranking and chronicle use a 1.7-second timer.

## Run and verify

1. Start the existing local website stack and open `http://127.0.0.1:3000/scoreboard?bossdemo=1` on a WebGL2-capable desktop browser. The demo cycles three teams through gain and loss events every 3.8 seconds.
2. Check that blue and red bolts remain narrow, launch together, and reach their ships before the score changes on screen. After a red strike, check for gray smoke.
3. Watch for at least 48 seconds to see one complete patrol loop and multiple UFO orientations. Check the beacon pulses on the player ships and BOSS.
4. For production integration, open `/scoreboard` without `bossdemo=1`. The real state feed supplies SLA changes. The demo query is local to the browser and should not be linked from production navigation.

Verification performed here: JavaScript syntax checks passed for the changed modules; the local page and beacon asset returned HTTP 200; the browser demo rendered the moving BOSS, round red beacons, and simultaneous narrow lightning. A 4K monitor was not available for a physical pixel-level check; the renderer is configured to target up to 4K and may reduce resolution when the GPU cannot sustain frame rate.

## Tuning values

- Patrol cycle and route waypoints: `boss.js`, `t / 48` and `patrol`.
- UFO rotation: `boss.js`, `group.rotation.set(...)`.
- Strike travel and red/blue width: `boss.js`, `STRIKE_SECONDS` and `beam.mesh.scale`.
- Beacon pulse: `beacon.js`, `Math.sin(t * 2.2 + phase)`.
- Maximum physical output resolution: `scene.js`, `3840 * 2160` in `resize()`.

No mobile sizing changes were made.
