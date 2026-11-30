# Boss UFO and SLA Lightning: Integration Handoff

Updated 2026-11-30 for the World Arena 3D scoreboard. This is a browser-side effect driven by the existing `/scoreboard` state feed. It does not write scores or change ForcAD.

## Completed work

- Built a procedural BOSS saucer at 80% of player ship scale. The hull is smooth dark metal, with a continuous 128-segment silhouette, a recessed underside, a dark dome, integrated collar rings, a blue emitter, and circular perimeter and underside lights. These details follow the 14 views in `phi_thuyen_360_views/`. The BOSS label retains the skull icon.
- Corrected the lathe profile winding so the hull's top and underside face outward. The previous winding made the connecting deck disappear from some angles, leaving the rim and lights looking hollow. The continuous surface now joins the dome, outer rim, and underside like the supplied reference close-up.
- Removed the red beacon from player ships and the distant fleet. Only the BOSS has the small, gently pulsing red beacon. EMBER's old rectangular rim lights remain replaced by round sphere lights.
- Rendered the arena at the display's physical pixel ratio up to 3840×2160. The composer uses multisample anti-aliasing: four samples up to Full HD, two above Full HD. Bloom is narrower and requires a brighter source, so metallic edges and the dome stay sharper. The existing adaptive quality fallback still protects slow GPUs. The procedural ship geometry does not have a fixed raster resolution.
- Changed the patrol to a smooth, closed route in normalized screen coordinates. Its waypoints run near the left, right, top, and bottom edges and vary depth. The UFO continues its 360° yaw rotation and gentle tilt. The former 48-second route now takes about 22.9 seconds: 40% faster followed by another 50% increase, compounded to 2.1× speed.
- Added screen-space ship avoidance. Each frame, the BOSS and player centers are projected through the current camera. Projected ship radii plus an 18 px margin push the BOSS route away from players, then the route is clamped inside the visible frame and mapped back to a 3D world point at its chosen depth. This prevents the visual pass-through shown in the supplied screenshots while preserving smooth movement.
- Made red and blue bolts use the same lightning silhouette and width. The red bolt uses `boss-red.jpeg` for intensity detail and the blue asset for the common alpha shape. Red opacity is 0.975 versus blue opacity 0.65, a 1.5× intensity setting. All affected ships still receive a simultaneous strike.
- Increased checker event throughput by 30%: its queue cooldown is `0.5 / 1.3` seconds. The local dummy cycle now runs every 2.9 seconds instead of 3.8 seconds. In a live match, strikes remain tied to actual SLA updates; no extra score events are invented.
- Added a small camera shake at each impact. Negative hits still start a six-second smoke trail. A `checker-impact` event releases the ranking, checker chronicle, and rank plates only after all bolts in a batch have landed.

## Source map

| File | Purpose |
| --- | --- |
| `platform/MekoDataCTF_Website/public/arena-ui/arena3d/boss.js` | Screen-coordinate patrol, ship avoidance, lightning textures, strikes, impact event, and smoke. |
| `platform/MekoDataCTF_Website/public/arena-ui/arena3d/beacon.js` | Spherical red lens and radial pulse, now used only by BOSS. |
| `platform/MekoDataCTF_Website/public/arena-ui/arena3d/ships.js` | High-detail UFO model, high-resolution hull panel texture, round EMBER lights. |
| `platform/MekoDataCTF_Website/public/arena-ui/arena3d/scene.js` | UFO integration, SLA event queue, impact shake, rank-plate reveal, and renderer quality. |
| `platform/MekoDataCTF_Website/public/js/scoreboard-ui.js` | SLA delta detection and checker chronicle reveal. |
| `platform/MekoDataCTF_Website/public/js/arena.js` | Ranking reveal and local demo data. |
| `platform/MekoDataCTF_Website/views/scoreboard.ejs` | Browser cache versions for changed scripts. |
| `platform/MekoDataCTF_Website/public/arena-ui/assets/boss-{green,red}.jpeg`, `boss-skull.avif` | Lightning and skull source assets. |

## Event flow

1. `arena.js` receives a new score state and emits `arena-state`.
2. `scoreboard-ui.js` compares each team's SLA against the prior state, assigns event IDs, and publishes a `crypto-range:state` event with a `checker` batch.
3. `scene.js` starts all BOSS bolts in that batch at one timestamp. The BOSS itself continues patrolling.
4. `boss.js` grows each bolt toward its target over 1.25 seconds. At impact it shows the floating SLA value; negative hits also start smoke. Once every bolt in that batch lands, it emits `checker-impact` with the batch ID.
5. The ranking, checker chronicle, and arena plates then reveal the new state. In the 2D fallback, the ranking and chronicle use a 1.7-second timer.

## Run and verify

1. Start the existing local website stack and open `http://127.0.0.1:3000/scoreboard?bossdemo=1` on a WebGL2-capable desktop browser. The demo cycles three teams through positive and negative SLA changes every 2.9 seconds, without changing server data.
2. Confirm that red and blue bolts share their shape and width, launch together, and hit before scores change. After a red hit, verify gray smoke and a slight camera shake.
3. Watch at least 23 seconds for a complete patrol. Check all four frame edges, near and far depth, and clearance around player ships. Check that the red top beacon exists only on the BOSS.
4. For live integration, open `/scoreboard` without `bossdemo=1`. Real SLA updates drive the effect. Keep the demo query out of production navigation.

Verification performed here: JavaScript syntax checks passed; the local scoreboard returned HTTP 200; the Full HD (1920×1080) browser demo rendered the revised UFO, narrow red/blue lightning, edge-to-edge movement, and no red beacon on player ships. Twelve position samples during one patrol ranged from x=135 to x=1765 px and y=84 to y=805 px in the 1905×1080 arena. For the hull fix, a direct geometry scan found no nonfinite vertices and confirmed outward top and underside normals; a local Chromium preview showed a continuous dark saucer surface. The in-app browser timed out during the final screenshot capture. The browser had previously logged a nonfatal Three.js bounding-sphere warning. A physical 4K display was not available for pixel-level verification.

## Tuning values

- Patrol speed: `PATROL_SECONDS` in `boss.js` (`48 / (1.4 * 1.5)`).
- Patrol coverage: normalized x/y/depth waypoints in `boss.js`.
- Avoidance margin: `clearance` in `boss.js`.
- Bolt shape, width, and red intensity: `lightningTexture`, `beam.mesh.scale`, and `intensity` in `boss.js`.
- Impact shake and firing cooldown: `shake` and `nextEventAt` in `scene.js`.
- Maximum physical output resolution and anti-aliasing: `resize()` in `scene.js`.

No mobile sizing changes were made.
