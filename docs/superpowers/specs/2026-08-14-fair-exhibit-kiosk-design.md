# Fair Exhibit Kiosk — Design

**Date:** 2026-08-14
**Status:** Awaiting review
**Runway:** Under one week

## Goal

A self-contained touchscreen kiosk for an upcoming fair that showcases four projects. Visitors see stylized 3D forms of each project floating and rotating; tapping one opens a detail page about that project.

The exhibit must survive a fair hall unattended: no internet, no microphone, no camera, no external services, and no ability for a visitor to break it into a state that needs a keyboard to recover.

## Non-goals

Explicitly **not** part of this exhibit:

- **KAIRA's runtime.** No `supervisor.py`, no ZMQ bus, no `liveapi.py`, no `stt_processor.py`, no `face_reco/`, no WebRTC, no Gemini Live API. None of it runs. KAIRA appears only as one of three subjects on the screen.
- Voice interaction, speech recognition, face recognition, or person tracking.
- Any network call at fair time.
- Any backend, database, or user accounts.
- A build step, bundler, or npm dependency tree.

The current KAIRA codebase is untouched by this work. This is a new, isolated directory.

## Why this shape

The original instinct was that the Gemini Live API budget was the blocker. It isn't the main one — the Live API has a free tier, and a one-day demo is a few hours of session time. The real fair-day risks are a loud hall destroying open-mic STT, hostile venue wifi killing a live WebSocket mid-answer, missing dlib model files, and an eight-process ZMQ topology that must boot in order on unfamiliar hardware.

Since the exhibit turned out to be a **project showcase** rather than a robot-you-talk-to, all of that risk is simply removed rather than mitigated. The deliverable needs no runtime at all.

## Architecture

Single static page. Two rendering layers with a strict split:

| Layer | Owns | Why |
|---|---|---|
| **WebGL canvas** (Three.js) | The three 3D objects, lighting, camera | The only thing that genuinely needs 3D |
| **DOM overlay** (HTML/CSS) | All text — project labels, detail panel, back button | Crisp text, real typography, no font loading into Three, no `TextGeometry` |

Project labels track their objects by projecting each object's world position to screen space each frame and setting a DOM element's transform. This avoids 3D text entirely.

**Files:**

```
exhibit/
  index.html          # markup + DOM overlay
  main.js             # scene, loop, interaction, state
  shapes.js           # one procedural builder function per project
  style.css
  projects.json       # all copy and image paths — the only file content-editors touch
  vendor/three/       # vendored Three.js module + STLLoader + bloom addons
  models/             # Blender_Version_cage.stl
  images/             # detail-page imagery
tests/                # node --test, stdlib only
```

**Serving:** `python3 -m http.server 8000` (stdlib — already on the machine, no install), displayed via `chromium --kiosk http://localhost:8000`.

A local server is required rather than opening `file://` directly because ES module imports and `fetch` of `projects.json` are blocked under the `file://` origin in Chromium.

**Dependencies:** Three.js only, vendored into the repo. No npm, no CDN, no internet at runtime.

Vendored addon set is deliberately minimal: `STLLoader` (for the one real model, see Robo Cage below) plus the bloom post-processing chain (see Durability below). No `GLTFLoader`, no `OrbitControls`, no font loaders.

## The four objects

Three of the four are built procedurally from Three.js primitives — boxes, cylinders, spheres, tori — composed in code. No Blender in the pipeline for those.

This is the central schedule decision: modelling is the long pole and cannot be compressed inside a week. Procedural shapes are ~20–40 lines each and can be iterated in a minute rather than an hour.

The fourth, the robo cage, ships as a real STL that already exists. Mixing one real model among stylized ones reads as intentional rather than inconsistent, provided it is forced into the same material language — which it is, since STL carries geometry only and no colour.

All four share that material language so unrelated subjects read as one exhibit:

- **Body:** matte, desaturated, low roughness variance
- **Accent:** emissive, one signature colour per project, carrying the "live" glow

### 1. KAIRA — Autonomous Mobile Platform

Built from the engineering drawing at `references/WhatsApp Image 2026-08-14 at 01.54.42.jpeg` (AMP-001-C, 1800mm tall, 914mm to drive-module top, Ø482mm drive wheels).

The drawn design is already faceted and angular, so the low-poly build reads as the actual robot rather than a simplification of it.

| Part | Height band (normalized) | Geometry |
|---|---|---|
| Kiosk screen | 0.88 – 1.00 | Tilted rounded panel, emissive face — the primary accent |
| Neck post | 0.83 – 0.88 | Thin cylinder |
| Upper torso | 0.63 – 0.83 | Tapered faceted shell (the distinctive angular chest) |
| Arms ×2 | flanking torso | Shoulder actuator disc, upper arm, elbow, forearm at rest |
| Lower chassis | 0.51 – 0.63 | Faceted column with recessed emissive battery window |
| Drive base | 0.27 – 0.51 | Chamfered angular housing |
| Drive wheels ×2 | Ø0.27 | Torus + rim |
| Rear caster | small | Sphere + fork |

Omitted deliberately: wheel tread detail, the Detail-A drive module exploded view, hand articulation. Invisible at tile scale.

Accent moment: the tilted screen catches light as it sweeps past front during rotation.

### 2. Bicycle-sharing lock

Stylized bicycle — two torus wheels, cylinder frame triangle, handlebar and seat stubs — with a **glowing U-lock shackle clamped on the rear wheel**.

The lock is the emissive accent and the actual product; the bicycle is context that makes the lock legible. A U-lock alone would not read as bike-sharing.

### 3. Trading platform

No physical form exists, so this gets an abstract-but-specific treatment: a **3D candlestick chart** — a row of extruded candle bodies stepping upward with thin wick cylinders, and a ribbon line threading through them along a curve.

Nobody mistakes a candlestick chart for anything else. This is why "generic geometric shapes" was rejected: an abstract cube says nothing, a candlestick says trading.

### 4. Robo cage — real STL

Ships the existing model at `references/Blender_Version_cage.stl`, copied into `exhibit/models/`.

Verified properties: binary STL, 13,632 triangles, bounds 17.0 × 11.1 × 16.0 units, origin **not** centred (Y spans −2.5 to 8.6).

Two normalizations are required at load, and both are the reason this needs its own task rather than being a one-liner:

1. **Centre it.** Compute the bounding box and translate the geometry so its centre sits at the origin — otherwise it orbits visibly off-axis while the other three spin true.
2. **Scale it.** Divide by its bounding-box height and multiply by the shared normalized tile height, so it sits at the same visual scale as the procedural three.

STL carries geometry only — no colour, no material, no UVs. That is convenient here: the shared matte body material and emissive accent are applied in code exactly as for the procedural objects, so it cannot clash. `computeVertexNormals()` is called after centring to guarantee correct shading regardless of how the exporter wrote facet normals.

13,632 triangles is negligible for any GPU; no decimation.

## Interaction model

Landscape monitor/TV, touchscreen input.

**Attract view (default).** The four objects sit in a shallow horizontal arc. Each rotates on its own axis at a slightly different speed and bobs gently on an offset sine. The camera drifts slowly so the frame is never fully static. Dark background, vignette. Project name floats beneath each object.

**Tap an object.** It moves forward and settles into a slow spin on the left third of the screen. The other three recede and dim. The detail panel slides in from the right with that project's copy and images. **The 3D never stops moving behind the panel** — a still 3D scene reads as a screenshot, and motion is what separates an exhibit from a web page.

**Return.** A large persistent back button, plus a **45-second no-touch idle timer** that returns to the attract view automatically. Visitors walk away mid-read; the exhibit must reset itself without staff intervention.

**Touch specifics:**

- Hit targets are invisible spheres substantially larger than the visible geometry, raycast on tap
- No hover states anywhere — they do not exist on touch and produce stuck-highlight bugs
- `touch-action: none` on the canvas so pinch-zoom and scroll cannot displace the exhibit
- Detail-panel body text scrolls; the page itself never does

## Data contract

`projects.json` holds every piece of copy. Content edits never require touching code — someone can fix a typo at the fair with a text editor.

```json
{
  "projects": [
    {
      "id": "kaira",
      "shape": "kaira",
      "name": "KAIRA",
      "tagline": "...",
      "accent": "#4da6ff",
      "body": ["paragraph one", "paragraph two"],
      "tech": ["Python", "..."],
      "team": ["..."],
      "images": ["images/kaira-1.jpg"]
    }
  ]
}
```

`shape` maps to a builder function in `shapes.js`. `accent` drives that project's emissive colour.

## Durability requirements

These are the fair-day failure modes worth spending code on:

1. **Loud validation on load.** `projects.json` is validated against required fields at startup. A missing field throws a visible error on the screen during setup rather than rendering a blank tile discovered by a visitor. This is the one non-trivial check the build leaves behind.
2. **Missing image tolerance.** A detail-page image that fails to load is hidden, not rendered as a broken-image icon. Text content still displays.
3. **STL load is the only async asset.** The scene does not render the attract view until it resolves. If the STL fails to load, the other three objects still display and the cage tile is omitted rather than the whole exhibit failing — one missing tile beats a black screen at a fair.
4. **Idle reset.** Covered above — 45s.
5. **No network path.** Nothing fetches from outside `localhost`. Venue wifi being down changes nothing.
6. **Bloom kill-switch.** Emissive glow is rendered with Three's `UnrealBloomPass`. This is the single largest visual-quality lever for a dark scene with glowing accents, and is the one deliberate exception to the no-addons rule — it costs ~6 vendored files. A single config flag disables it if the fair machine's GPU can't hold 60fps, and the exhibit still looks correct without it.

Performance target is 60fps. Three low-poly objects, one 13.6k-triangle STL, and bloom is trivial for any GPU of the last decade; the flag exists for unknown venue hardware, not expected load.

## Content inputs required

The build can start immediately and complete the attract view without these, but the detail pages cannot ship without:

- **Per project** (KAIRA, bike-share lock, trading platform, robo cage): tagline (one line), body copy (1–2 paragraphs), tech list, team names
- **Per project:** at least one image for the detail page — the pages look thin without imagery

The robo cage additionally needs a one-line description of *what it is and does* — the STL gives its form but not its purpose.

These are content, not engineering. They can land later in the week; `projects.json` is the only file they touch.

## Out of scope

- Any change to existing KAIRA code
- A second "KAIRA can talk" interaction mode
- Analytics, visitor counters, or logging
- Multi-language support
- Modelling any *further* real 3D assets. The existing robo-cage STL ships as-is; the other three stay procedural. Revisit only if the fair recurs with a longer runway.
