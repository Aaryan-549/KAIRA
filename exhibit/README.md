# Fair Exhibit Kiosk

Offline touchscreen showcase of four projects. No internet, no backend, no build step.

## Run it

```bash
./run.sh
```

Opens Chromium fullscreen at `http://localhost:8000`. Close the window to stop.

To run on a different port: `PORT=9000 ./run.sh`

## Editing content

All text lives in `projects.json`. Edit it, then reload the page (F5) — no rebuild.

Each project needs every one of these fields, or the exhibit shows a red error
naming exactly what is missing:

| Field | Type | Notes |
|---|---|---|
| `id` | string | unique |
| `shape` | string | one of `kaira`, `bikelock`, `trading`, `cage` |
| `name` | string | shown under the object and as the page heading |
| `tagline` | string | one line |
| `accent` | string | `#rrggbb` — drives that object's glow colour |
| `body` | string[] | one entry per paragraph |
| `tech` | string[] | shown as pills |
| `team` | string[] | shown as pills |
| `images` | string[] | paths relative to `exhibit/`, e.g. `images/cage-1.jpg` |

Adding photos: drop files in `exhibit/images/` and list them in `images`.
A path that does not resolve is hidden rather than showing a broken icon.

**The placeholder copy currently in `projects.json` is generic.** Replacing it
with real taglines, descriptions, team names and photos is the remaining work
before the fair, and none of it requires a code change.

## Fair-day checklist

1. Run `./run.sh` and confirm all four objects appear
2. Tap each object, confirm its detail page opens and Back works
3. Leave a detail page open 45 seconds, confirm it resets on its own
4. Disconnect the network entirely and reload — it must behave identically
5. Check the screen at the actual viewing distance; labels should be readable

## If something goes wrong

**Red "Exhibit failed to start" screen** — the message names the exact problem,
usually a malformed `projects.json`. Fix and reload.

**One object is missing** — the STL failed to load. The other three still work
and the arc tightens to close the gap. Check that
`exhibit/models/Blender_Version_cage.stl` exists.

**Choppy animation** — open `scene.js` and set `BLOOM_ENABLED = false`, reload.
Costs the glow, restores the framerate.

**Black screen** — the machine's browser may lack WebGL. Check `chrome://gpu`.
This is the one failure with no in-page fallback, so test on the actual fair
machine before the day.

## How it fits together

| File | Responsibility |
|---|---|
| `index.html` | Markup, DOM overlay, and the import map the vendored addons need |
| `main.js` | Boot, render loop, selection state |
| `scene.js` | Camera, lights, bloom, `arcPositions()` |
| `shapes.js` | `TILE_SIZE`, materials, the three procedural builders, `normalizeToTile()` |
| `cage.js` | STL load and normalization for the one real model |
| `content.js` | `projects.json` validation |
| `detail.js` | Detail-panel HTML (escaped) |
| `interaction.js` | Tap raycasting and the idle timer |

Two rendering layers, strictly separated: the WebGL canvas draws **only** the
3D objects and the grid backdrop; all text and the HUD chrome are DOM on top,
positioned by projecting world coordinates to screen space. That keeps type
and hairlines pixel-sharp and avoids loading fonts into Three.js.

### Motion smoothness

Three things keep the animation from juddering. If you edit the render loop,
don't undo them:

1. **The float is added on top of an eased base position, never written back.**
   `tile.base` is what lerps toward the target; the sine bob is applied to
   `pivot.position` afterwards. Adding the bob directly and then easing *from*
   that position next frame feeds the oscillation into the easing and the whole
   scene visibly vibrates.
2. **`EffectComposer` gets an explicitly multisampled render target**
   (`samples: 4`). It renders into its own buffer and does **not** inherit the
   renderer's `antialias: true`, so without this, slowly rotating low-poly
   edges crawl and shimmer.
3. **Labels are positioned with `transform: translate3d()`, never `left`/`top`.**
   Transforms composite on the GPU at subpixel precision; `left`/`top` dirty
   layout every frame and snap to whole pixels.

`dt` is also clamped to 1/30s so a dropped frame or tab switch can't make
everything lurch in one step.

### Visual style

Dark HUD, cyan chrome, per-project accent colours. The HUD frame (corner
brackets, side ticks, rules, corner tags, scanline sweep) lives in `#hud` in
`index.html` and is styled entirely in `style.css` — edit the `--hud` custom
properties there to retint it. The corner tag text is plain HTML; change the
PLEX line or the "TAP A MODULE TO INSPECT" prompt directly in the markup.

The 3D backdrop (PLEX wordmark, grid floor, light pool) is `buildBackdrop()`
in `scene.js`. It is deliberately kept below the bloom threshold so only the
object accents glow.

**The large PLEX wordmark** is `buildWordmark()` — text drawn into a 2D canvas
and mapped onto a plane at `z = -7.5`, so it sits *behind* the models in real
depth and the scene fog fades it. It is not a DOM layer: the WebGL canvas is
opaque, so anything behind it would be invisible, and anything in the `#hud`
overlay would float on top of the models instead.

To change it: edit the `fillText` calls in `buildWordmark()`. To move or resize
it, adjust `PlaneGeometry(12, 5.6)` and `plane.position`. The vertical placement
is tight by design — the wordmark has to clear the tops of the models below and
the frame edge above, so if you enlarge it, re-check both.

Objects are normalized on their **largest dimension**, not their height — the
bicycle is wide and short while the robot is tall and narrow, so equalizing
height would scale the bicycle to ~4.7 units across and overlap its neighbours.

## Tests

```bash
node --test
```

Stdlib only — no test framework installed. Run from the repository root.

Note: `node --test tests/` does **not** work on Node 26 (it resolves the
argument as a module path). Use bare `node --test`, which auto-discovers.

## Optional: Ask KAIRA (voice)

If the KAIRA voice service is running, the KAIRA tile's detail panel gains a
push-to-talk button — ask a spoken question about Thapar and hear a spoken
answer, fully offline. See `../kaira_service/README.md`.

It is **strictly additive**. `voice.js` probes `http://127.0.0.1:8770/health` at
boot; if the service is absent the button is never rendered and everything here
behaves exactly as documented above. Do not make the showcase depend on it.

To enable:

```bash
ollama serve                 # terminal 1
./../kaira_service/run.sh    # terminal 2
./run.sh                     # terminal 3
```

## What this is not

The showcase itself runs none of the original KAIRA pipeline. No camera, no face
recognition, no person tracking, no ZMQ, no WebRTC, no Gemini API, no network
calls — it is a static page.

The optional voice service above adds a microphone and a local LLM, but still
makes no internet requests: Ollama, Whisper, Piper and the RAG index are all on
`127.0.0.1`.
