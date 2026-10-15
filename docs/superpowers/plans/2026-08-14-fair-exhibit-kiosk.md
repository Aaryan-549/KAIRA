# Fair Exhibit Kiosk Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a self-contained, offline touchscreen kiosk that displays four project showcase objects floating in 3D; tapping one opens a detail page.

**Architecture:** A single static page with a strict two-layer split — a Three.js WebGL canvas renders only the 3D objects, while all text (labels, detail panel, back button) is DOM overlaid on top and positioned by projecting 3D world positions to screen space. Three objects are built procedurally from Three.js primitives; the fourth loads an existing binary STL. Content lives entirely in `projects.json`.

**Tech Stack:** Vanilla ES modules, Three.js 0.185.1 (vendored, no npm at runtime), `python3 -m http.server` for serving, `node --test` + `node:assert` (both stdlib) for tests. No bundler, no build step, no framework, no runtime dependencies beyond vendored Three.js.

## Global Constraints

- **NO GIT COMMANDS.** The user has forbidden all git actions for this project (recorded in `CLAUDE.md`). Every "Commit" step in this plan means **stage nothing and run nothing** — instead, state that the task is complete and list the files changed. The user commits manually.
- Three.js version is pinned to exactly **0.185.1**. Do not upgrade.
- `three.module.js` **requires** its sibling `three.core.js` in the same directory. Copying one without the other silently breaks at load.
- All Three.js addons import the bare specifier `'three'` and therefore require the import map in `index.html`. Do not rewrite addon imports to relative paths.
- No network access at runtime. No CDN links, no `fetch` beyond `localhost`, no web fonts.
- No npm packages installed into the project. `npm pack` is used once, at build time, purely to obtain vendored files.
- Target: 60fps, landscape monitor/TV, touchscreen input.
- No hover states anywhere — they do not exist on touch and produce stuck-highlight bugs.
- Project display names, exactly: `KAIRA`, `Bike-Share Lock`, `Trading Platform`, `Robo Cage`.
- All work happens in a new `exhibit/` directory and a new `tests/` directory. **No existing KAIRA file is modified.**
- `TILE_SIZE = 2.0` world units is the **largest dimension** every object is normalized to — not its height. Height-normalization is wrong here: the bicycle is wide and short (raw 1.72 × 0.74) while the robot is tall and narrow, so equalizing height would scale the bicycle to ~4.7 units wide and overlap its neighbours. Equalizing the largest dimension gives every object the same footprint regardless of aspect.

---

### Task 1: Project scaffold and vendored Three.js

**Files:**
- Create: `exhibit/index.html`
- Create: `exhibit/style.css`
- Create: `exhibit/vendor/three/three.module.js` (copied)
- Create: `exhibit/vendor/three/three.core.js` (copied)
- Create: `exhibit/vendor/three/addons/loaders/STLLoader.js` (copied)
- Create: `exhibit/vendor/three/addons/postprocessing/{EffectComposer,Pass,RenderPass,ShaderPass,MaskPass,UnrealBloomPass,OutputPass}.js` (copied)
- Create: `exhibit/vendor/three/addons/shaders/{CopyShader,LuminosityHighPassShader,OutputShader}.js` (copied)
- Create: `exhibit/models/Blender_Version_cage.stl` (copied)
- Test: `tests/vendor.test.mjs`

**Interfaces:**
- Consumes: nothing (first task)
- Produces: the vendored path `exhibit/vendor/three/three.module.js`, importable as the bare specifier `three` via the import map declared in `exhibit/index.html`.

- [ ] **Step 1: Write the failing test**

Create `tests/vendor.test.mjs`:

```javascript
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, statSync } from 'node:fs';

const V = 'exhibit/vendor/three';

const REQUIRED = [
  `${V}/three.module.js`,
  `${V}/three.core.js`,
  `${V}/addons/loaders/STLLoader.js`,
  `${V}/addons/postprocessing/EffectComposer.js`,
  `${V}/addons/postprocessing/Pass.js`,
  `${V}/addons/postprocessing/RenderPass.js`,
  `${V}/addons/postprocessing/ShaderPass.js`,
  `${V}/addons/postprocessing/MaskPass.js`,
  `${V}/addons/postprocessing/UnrealBloomPass.js`,
  `${V}/addons/postprocessing/OutputPass.js`,
  `${V}/addons/shaders/CopyShader.js`,
  `${V}/addons/shaders/LuminosityHighPassShader.js`,
  `${V}/addons/shaders/OutputShader.js`,
];

test('all required three.js files are vendored', () => {
  for (const f of REQUIRED) {
    assert.ok(existsSync(f), `missing vendored file: ${f}`);
  }
});

test('three.js imports cleanly in node', async () => {
  const THREE = await import(`../${V}/three.module.js`);
  assert.equal(typeof THREE.Group, 'function');
  assert.equal(typeof THREE.BoxGeometry, 'function');
});

test('robo cage STL is present and is a binary STL', () => {
  const p = 'exhibit/models/Blender_Version_cage.stl';
  assert.ok(existsSync(p), 'STL not copied into exhibit/models/');
  assert.equal(statSync(p).size, 681684, 'STL size changed — re-verify triangle count');
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/vendor.test.mjs`
Expected: FAIL — `missing vendored file: exhibit/vendor/three/three.module.js`

- [ ] **Step 3: Vendor the files**

Run exactly this from the repo root:

```bash
mkdir -p exhibit/vendor/three/addons/{loaders,postprocessing,shaders} exhibit/models tests
TMP=$(mktemp -d)
( cd "$TMP" && npm pack three@0.185.1 >/dev/null 2>&1 && tar -xzf three-0.185.1.tgz )

cp "$TMP/package/build/three.module.js" exhibit/vendor/three/
cp "$TMP/package/build/three.core.js"   exhibit/vendor/three/
cp "$TMP/package/examples/jsm/loaders/STLLoader.js" exhibit/vendor/three/addons/loaders/

for f in EffectComposer Pass RenderPass ShaderPass MaskPass UnrealBloomPass OutputPass; do
  cp "$TMP/package/examples/jsm/postprocessing/$f.js" exhibit/vendor/three/addons/postprocessing/
done

for f in CopyShader LuminosityHighPassShader OutputShader; do
  cp "$TMP/package/examples/jsm/shaders/$f.js" exhibit/vendor/three/addons/shaders/
done

cp references/Blender_Version_cage.stl exhibit/models/
rm -rf "$TMP"
```

- [ ] **Step 4: Create `exhibit/index.html`**

The import map is what lets the vendored addons resolve their bare `'three'` imports. Without it, every addon fails to load.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<title>Project Showcase</title>
<link rel="stylesheet" href="./style.css">
<script type="importmap">
{
  "imports": {
    "three": "./vendor/three/three.module.js",
    "three/addons/": "./vendor/three/addons/"
  }
}
</script>
</head>
<body>
  <canvas id="scene"></canvas>

  <div id="labels" aria-hidden="true"></div>

  <div id="boot-error" hidden></div>

  <section id="detail" hidden>
    <button id="back" type="button">Back</button>
    <div id="detail-content"></div>
  </section>

  <script type="module" src="./main.js"></script>
</body>
</html>
```

- [ ] **Step 5: Create `exhibit/style.css`**

```css
* { box-sizing: border-box; margin: 0; padding: 0; }

html, body {
  width: 100%; height: 100%; overflow: hidden;
  background: #06080d;
  color: #e8edf5;
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
  -webkit-user-select: none; user-select: none;
}

#scene {
  position: fixed; inset: 0;
  width: 100%; height: 100%;
  display: block;
  touch-action: none;
}

#labels { position: fixed; inset: 0; pointer-events: none; }

.label {
  position: absolute;
  transform: translate(-50%, 0);
  text-align: center;
  font-size: clamp(16px, 1.6vw, 26px);
  letter-spacing: 0.04em;
  text-shadow: 0 2px 12px rgba(0,0,0,0.8);
  white-space: nowrap;
  transition: opacity 400ms ease;
}

#boot-error {
  position: fixed; inset: 0;
  display: flex; align-items: center; justify-content: center;
  background: #1a0505; color: #ffb4b4;
  font-size: 20px; line-height: 1.6; padding: 6vw;
  text-align: left; white-space: pre-wrap; z-index: 100;
}

#detail {
  position: fixed; top: 0; right: 0;
  width: 46vw; height: 100%;
  background: rgba(10, 13, 20, 0.92);
  backdrop-filter: blur(20px);
  border-left: 1px solid rgba(255,255,255,0.08);
  padding: 5vh 4vw;
  overflow-y: auto;
  transform: translateX(0);
  transition: transform 500ms cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 10;
}

#detail[hidden] { display: block; transform: translateX(100%); pointer-events: none; }

#back {
  appearance: none; border: 1px solid rgba(255,255,255,0.2);
  background: transparent; color: inherit;
  font: inherit; font-size: 18px;
  padding: 18px 36px; border-radius: 999px;
  margin-bottom: 4vh; cursor: pointer;
  touch-action: manipulation;
}

#detail h1 { font-size: clamp(28px, 3vw, 48px); margin-bottom: 0.4em; }
#detail .tagline { font-size: clamp(16px, 1.4vw, 22px); opacity: 0.7; margin-bottom: 1.6em; }
#detail p { font-size: clamp(15px, 1.1vw, 19px); line-height: 1.7; margin-bottom: 1.2em; opacity: 0.9; }
#detail h2 { font-size: 14px; letter-spacing: 0.16em; text-transform: uppercase; opacity: 0.5; margin: 2em 0 0.8em; }
#detail ul { list-style: none; display: flex; flex-wrap: wrap; gap: 10px; }
#detail li { border: 1px solid rgba(255,255,255,0.15); border-radius: 999px; padding: 8px 18px; font-size: 15px; }
#detail img { width: 100%; border-radius: 12px; margin-top: 2em; display: block; }
```

- [ ] **Step 6: Run test to verify it passes**

Run: `node --test tests/vendor.test.mjs`
Expected: PASS — 3 tests passing

- [ ] **Step 7: Task complete — do NOT commit**

Per the Global Constraints, run no git command. Report:

```
Task 1 complete. Files created:
  exhibit/index.html
  exhibit/style.css
  exhibit/vendor/three/ (13 files)
  exhibit/models/Blender_Version_cage.stl
  tests/vendor.test.mjs
```

---

### Task 2: Content data file and loud validation

**Files:**
- Create: `exhibit/projects.json`
- Create: `exhibit/content.js`
- Test: `tests/content.test.mjs`

**Interfaces:**
- Consumes: nothing from Task 1 at the code level.
- Produces:
  - `validateProjects(data) -> Project[]` — throws `Error` with a message naming the offending project id and field if invalid. Exported from `exhibit/content.js`.
  - `Project` object shape: `{ id: string, shape: string, name: string, tagline: string, accent: string, body: string[], tech: string[], team: string[], images: string[] }`
  - Valid `shape` values, exactly: `"kaira"`, `"bikelock"`, `"trading"`, `"cage"`

This is the durability requirement from the spec: a missing field must fail loudly during setup, not render a blank tile discovered by a visitor at the fair.

- [ ] **Step 1: Write the failing test**

Create `tests/content.test.mjs`:

```javascript
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { validateProjects, SHAPES } from '../exhibit/content.js';

const ok = () => ({
  projects: [{
    id: 'kaira', shape: 'kaira', name: 'KAIRA',
    tagline: 'A tagline', accent: '#4da6ff',
    body: ['para one'], tech: ['Python'], team: ['Someone'], images: [],
  }],
});

test('accepts a well-formed project', () => {
  const out = validateProjects(ok());
  assert.equal(out.length, 1);
  assert.equal(out[0].id, 'kaira');
});

test('throws naming the missing field and project id', () => {
  const bad = ok();
  delete bad.projects[0].tagline;
  assert.throws(() => validateProjects(bad), /kaira.*tagline/s);
});

test('throws on unknown shape id', () => {
  const bad = ok();
  bad.projects[0].shape = 'spaceship';
  assert.throws(() => validateProjects(bad), /spaceship/);
});

test('throws on malformed accent colour', () => {
  const bad = ok();
  bad.projects[0].accent = 'blue';
  assert.throws(() => validateProjects(bad), /accent/);
});

test('throws when body is a string instead of an array', () => {
  const bad = ok();
  bad.projects[0].body = 'just one paragraph';
  assert.throws(() => validateProjects(bad), /body/);
});

test('throws on empty project list', () => {
  assert.throws(() => validateProjects({ projects: [] }), /empty/i);
});

test('shipped projects.json is valid and covers all four shapes', () => {
  const data = JSON.parse(readFileSync('exhibit/projects.json', 'utf8'));
  const out = validateProjects(data);
  assert.equal(out.length, 4);
  assert.deepEqual([...new Set(out.map(p => p.shape))].sort(), [...SHAPES].sort());
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/content.test.mjs`
Expected: FAIL — `Cannot find module '../exhibit/content.js'`

- [ ] **Step 3: Write `exhibit/content.js`**

```javascript
export const SHAPES = ['kaira', 'bikelock', 'trading', 'cage'];

const STRING_FIELDS = ['id', 'shape', 'name', 'tagline', 'accent'];
const ARRAY_FIELDS = ['body', 'tech', 'team', 'images'];

export function validateProjects(data) {
  if (!data || !Array.isArray(data.projects)) {
    throw new Error('projects.json: expected a top-level "projects" array');
  }
  if (data.projects.length === 0) {
    throw new Error('projects.json: "projects" is empty — nothing to display');
  }

  data.projects.forEach((p, i) => {
    const who = p && p.id ? `project "${p.id}"` : `project at index ${i}`;

    for (const f of STRING_FIELDS) {
      if (typeof p?.[f] !== 'string' || p[f].trim() === '') {
        throw new Error(`projects.json: ${who} is missing required text field "${f}"`);
      }
    }
    for (const f of ARRAY_FIELDS) {
      if (!Array.isArray(p[f])) {
        throw new Error(`projects.json: ${who} field "${f}" must be an array`);
      }
    }
    if (!SHAPES.includes(p.shape)) {
      throw new Error(
        `projects.json: ${who} has unknown shape "${p.shape}" — expected one of ${SHAPES.join(', ')}`
      );
    }
    if (!/^#[0-9a-fA-F]{6}$/.test(p.accent)) {
      throw new Error(`projects.json: ${who} field "accent" must be a #rrggbb hex colour, got "${p.accent}"`);
    }
    if (p.body.length === 0) {
      throw new Error(`projects.json: ${who} field "body" has no paragraphs`);
    }
  });

  const ids = data.projects.map(p => p.id);
  const dupe = ids.find((id, i) => ids.indexOf(id) !== i);
  if (dupe) throw new Error(`projects.json: duplicate project id "${dupe}"`);

  return data.projects;
}
```

- [ ] **Step 4: Write `exhibit/projects.json`**

Copy is placeholder-but-complete so the exhibit renders end-to-end today; the user replaces the prose later without touching code. Every field is populated — there are no empty strings to trip validation.

```json
{
  "projects": [
    {
      "id": "kaira",
      "shape": "kaira",
      "name": "KAIRA",
      "tagline": "An autonomous mobile platform built to greet, guide and assist",
      "accent": "#4da6ff",
      "body": [
        "KAIRA is a 1.8-metre autonomous mobile platform designed as a roaming reception and information assistant. It combines a tilted touchscreen kiosk head, a two-degree-of-freedom articulated arm assembly, and a differential drive base with large drive wheels and a rear stabilising caster.",
        "The platform carries its own battery and compute in the torso chassis, allowing it to operate untethered throughout a venue."
      ],
      "tech": ["Python", "Computer Vision", "Speech Recognition", "Differential Drive"],
      "team": ["Team member"],
      "images": []
    },
    {
      "id": "bikelock",
      "shape": "bikelock",
      "name": "Bike-Share Lock",
      "tagline": "A smart lock that turns any bicycle into a shared one",
      "accent": "#4ade80",
      "body": [
        "A connected locking mechanism that lets a bicycle be unlocked on demand by an authorised rider, then re-secured automatically when the ride ends. The lock reports its state and location so the fleet can be tracked without dedicated docking stations.",
        "Removing the docking station is the point: any ordinary bicycle rack becomes a valid drop-off, which is what makes the scheme cheap enough to deploy across a campus."
      ],
      "tech": ["Embedded C", "BLE", "Mobile App"],
      "team": ["Team member"],
      "images": []
    },
    {
      "id": "trading",
      "shape": "trading",
      "name": "Trading Platform",
      "tagline": "Market data, strategy backtesting and execution in one interface",
      "accent": "#f5a524",
      "body": [
        "A trading platform that ingests live market data, lets a user define and backtest a strategy against historical price series, and then run that strategy against the live feed.",
        "The emphasis is on making the gap between a backtest and live execution as small as possible — the same strategy code path runs in both modes."
      ],
      "tech": ["Python", "WebSockets", "Time-Series Data"],
      "team": ["Team member"],
      "images": []
    },
    {
      "id": "cage",
      "shape": "cage",
      "name": "Robo Cage",
      "tagline": "Protective structural cage for the mobile platform",
      "accent": "#c084fc",
      "body": [
        "A structural cage designed to shield the robot's internals while keeping the drive assembly and sensors accessible for servicing. The lattice geometry keeps mass low while maintaining rigidity under impact.",
        "The model shown here is the actual CAD geometry, rendered directly from the exported mesh."
      ],
      "tech": ["CAD", "Blender", "3D Printing"],
      "team": ["Team member"],
      "images": []
    }
  ]
}
```

- [ ] **Step 5: Run test to verify it passes**

Run: `node --test tests/content.test.mjs`
Expected: PASS — 7 tests passing

- [ ] **Step 6: Task complete — do NOT commit**

Report files created: `exhibit/content.js`, `exhibit/projects.json`, `tests/content.test.mjs`.

---

### Task 3: Shared material language and procedural shape builders

**Files:**
- Create: `exhibit/shapes.js`
- Test: `tests/shapes.test.mjs`

**Interfaces:**
- Consumes: nothing from earlier tasks (Three.js only).
- Produces, all exported from `exhibit/shapes.js`:
  - `TILE_SIZE` — the number `2.0`
  - `makeMaterials(accentHex) -> { body: MeshStandardMaterial, accent: MeshStandardMaterial }`
  - `buildKaira(accentHex) -> THREE.Group`
  - `buildBikeLock(accentHex) -> THREE.Group`
  - `buildTrading(accentHex) -> THREE.Group`
  - `normalizeToTile(object3D) -> THREE.Group` — centres on origin and uniformly scales so the **largest** bounding-box dimension equals `TILE_SIZE`. Returns a **new wrapper Group**, not the object passed in.
  - `BUILDERS` — `{ kaira, bikelock, trading }`. Note: `cage` is deliberately absent because it loads asynchronously; Task 4 handles it.

`normalizeToTile` is the shared contract that keeps four unrelated objects at consistent visual scale, and it is what Task 4 reuses for the STL. Uniform scale is preserved so nothing is distorted — a short wide object stays short and wide, it just fits the same footprint.

- [ ] **Step 1: Write the failing test**

Create `tests/shapes.test.mjs`:

```javascript
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../exhibit/vendor/three/three.module.js';
import { BUILDERS, TILE_SIZE, normalizeToTile, makeMaterials } from '../exhibit/shapes.js';

const sizeOf = (obj) => {
  const v = new THREE.Vector3();
  new THREE.Box3().setFromObject(obj).getSize(v);
  return v;
};
const centreOf = (obj) => {
  const v = new THREE.Vector3();
  new THREE.Box3().setFromObject(obj).getCenter(v);
  return v;
};

test('exposes exactly the three procedural builders', () => {
  assert.deepEqual(Object.keys(BUILDERS).sort(), ['bikelock', 'kaira', 'trading']);
});

for (const [name, build] of Object.entries(BUILDERS)) {
  test(`${name}: builds a non-empty Group`, () => {
    const g = build('#4da6ff');
    assert.ok(g.isObject3D, 'not an Object3D');
    assert.ok(g.children.length > 0, 'group has no children');
  });

  test(`${name}: largest dimension normalizes to exactly TILE_SIZE`, () => {
    const s = sizeOf(normalizeToTile(build('#4da6ff')));
    const largest = Math.max(s.x, s.y, s.z);
    assert.ok(Math.abs(largest - TILE_SIZE) < 1e-3, `largest dim ${largest} != ${TILE_SIZE}`);
  });

  test(`${name}: normalizes centred on origin`, () => {
    const c = centreOf(normalizeToTile(build('#4da6ff')));
    assert.ok(c.length() < 1e-3, `centre off origin by ${c.length()}`);
  });

  test(`${name}: fits inside the per-tile footprint so it cannot overlap neighbours`, () => {
    const s = sizeOf(normalizeToTile(build('#4da6ff')));
    assert.ok(s.x <= TILE_SIZE + 1e-3, `width ${s.x} exceeds TILE_SIZE ${TILE_SIZE}`);
    assert.ok(s.y <= TILE_SIZE + 1e-3, `height ${s.y} exceeds TILE_SIZE ${TILE_SIZE}`);
    assert.ok(s.z <= TILE_SIZE + 1e-3, `depth ${s.z} exceeds TILE_SIZE ${TILE_SIZE}`);
  });

  test(`${name}: normalization is uniform — aspect ratio is preserved`, () => {
    const raw = sizeOf(build('#4da6ff'));
    const norm = sizeOf(normalizeToTile(build('#4da6ff')));
    assert.ok(Math.abs(raw.x / raw.y - norm.x / norm.y) < 1e-3, 'object was distorted by non-uniform scale');
  });

  test(`${name}: has at least one emissive accent mesh`, () => {
    const g = build('#4da6ff');
    let emissive = 0;
    g.traverse(o => {
      if (o.isMesh && o.material?.emissiveIntensity > 0) emissive++;
    });
    assert.ok(emissive > 0, 'no emissive accent found');
  });
}

test('kaira reads as taller than it is wide (upright robot silhouette)', () => {
  const s = sizeOf(BUILDERS.kaira('#4da6ff'));
  assert.ok(s.y > s.x, `expected upright, got ${s.x} wide x ${s.y} tall`);
});

test('makeMaterials applies the accent colour to the accent material only', () => {
  const { body, accent } = makeMaterials('#ff0000');
  assert.equal(accent.emissive.getHexString(), 'ff0000');
  assert.notEqual(body.color.getHexString(), 'ff0000');
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/shapes.test.mjs`
Expected: FAIL — `Cannot find module '../exhibit/shapes.js'`

- [ ] **Step 3: Write `exhibit/shapes.js`**

```javascript
import * as THREE from 'three';

// The largest dimension every object is scaled to fit — NOT height.
// See Global Constraints: equalizing height would blow the wide bicycle up
// to ~4.7 units across and overlap its neighbours in the arc.
export const TILE_SIZE = 2.0;

const BODY_COLOR = 0x9aa6b8;

export function makeMaterials(accentHex) {
  const body = new THREE.MeshStandardMaterial({
    color: BODY_COLOR, roughness: 0.55, metalness: 0.35, flatShading: true,
  });
  const accent = new THREE.MeshStandardMaterial({
    color: 0x0a0d14,
    emissive: new THREE.Color(accentHex),
    emissiveIntensity: 2.4,
    roughness: 0.3, metalness: 0.0,
  });
  return { body, accent };
}

export function normalizeToTile(obj) {
  const box = new THREE.Box3().setFromObject(obj);
  const centre = new THREE.Vector3();
  const size = new THREE.Vector3();
  box.getCenter(centre);
  box.getSize(size);

  // Centre first, so the scale below happens about the object's own middle
  // and rotation in the render loop spins it true rather than orbiting.
  obj.position.sub(centre);

  // Uniform scale on the LARGEST dimension — preserves aspect, guarantees the
  // object fits a TILE_SIZE cube no matter how wide or tall it is.
  const largest = Math.max(size.x, size.y, size.z);
  const scale = TILE_SIZE / largest;

  // Wrap so the centring offset above is not clobbered by the scale.
  const out = new THREE.Group();
  out.add(obj);
  out.scale.setScalar(scale);
  return out;
}

const mesh = (geo, mat, [x, y, z] = [0, 0, 0], rot = [0, 0, 0]) => {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.rotation.set(...rot);
  return m;
};

// ---------------------------------------------------------------------------
// KAIRA — AMP-001-C. Proportions taken from the engineering drawing at
// references/WhatsApp Image 2026-08-14 at 01.54.42.jpeg:
// 1800mm total height, 914mm to drive-module top, Ø482mm drive wheels.
// Built in raw units where 1.0 == 1800mm, then normalized by the caller.
// ---------------------------------------------------------------------------
export function buildKaira(accentHex) {
  const { body, accent } = makeMaterials(accentHex);
  const g = new THREE.Group();

  // Drive base: chamfered angular housing (0.27 - 0.51)
  g.add(mesh(new THREE.CylinderGeometry(0.30, 0.34, 0.24, 6), body, [0, 0.39, 0]));

  // Drive wheels, Ø0.268 (482/1800)
  const wheelGeo = new THREE.CylinderGeometry(0.134, 0.134, 0.07, 20);
  g.add(mesh(wheelGeo, body, [ 0.30, 0.134, 0], [0, 0, Math.PI / 2]));
  g.add(mesh(wheelGeo, body, [-0.30, 0.134, 0], [0, 0, Math.PI / 2]));

  // Rear stabilising swivel caster
  g.add(mesh(new THREE.SphereGeometry(0.05, 12, 10), body, [0, 0.05, -0.26]));

  // Lower chassis column (0.51 - 0.63) with emissive battery window
  g.add(mesh(new THREE.CylinderGeometry(0.19, 0.26, 0.14, 6), body, [0, 0.57, 0]));
  g.add(mesh(new THREE.BoxGeometry(0.16, 0.09, 0.02), accent, [0, 0.58, 0.19]));

  // Upper torso: tapered faceted shell (0.63 - 0.83)
  g.add(mesh(new THREE.CylinderGeometry(0.22, 0.17, 0.20, 6), body, [0, 0.73, 0]));

  // Arms: shoulder actuator disc, upper arm, elbow, forearm
  for (const side of [-1, 1]) {
    const sx = side * 0.235;
    g.add(mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.05, 14), body,
               [sx, 0.80, 0], [0, 0, Math.PI / 2]));                    // shoulder
    g.add(mesh(new THREE.BoxGeometry(0.05, 0.16, 0.05), body, [sx, 0.71, 0]));  // upper arm
    g.add(mesh(new THREE.SphereGeometry(0.032, 10, 8), body, [sx, 0.62, 0]));   // elbow
    g.add(mesh(new THREE.BoxGeometry(0.045, 0.15, 0.045), body, [sx, 0.545, 0]));// forearm
  }

  // Neck post (0.83 - 0.88)
  g.add(mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.05, 10), body, [0, 0.855, 0]));

  // Kiosk screen (0.88 - 1.00), tilted for user interaction — the hero accent
  const screen = new THREE.Group();
  screen.add(mesh(new THREE.BoxGeometry(0.42, 0.30, 0.025), body, [0, 0, 0]));
  screen.add(mesh(new THREE.PlaneGeometry(0.37, 0.25), accent, [0, 0, 0.014]));
  screen.position.set(0, 0.94, 0.02);
  screen.rotation.x = -0.28;
  g.add(screen);

  return g;
}

// ---------------------------------------------------------------------------
// Bike-share lock — stylized bicycle for context, glowing U-lock as the product.
// ---------------------------------------------------------------------------
export function buildBikeLock(accentHex) {
  const { body, accent } = makeMaterials(accentHex);
  const g = new THREE.Group();

  const wheelGeo = new THREE.TorusGeometry(0.34, 0.035, 10, 32);
  g.add(mesh(wheelGeo, body, [-0.52, 0.34, 0]));   // front
  g.add(mesh(wheelGeo, body, [ 0.52, 0.34, 0]));   // rear

  const tube = (len, pos, rot) =>
    g.add(mesh(new THREE.CylinderGeometry(0.022, 0.022, len, 8), body, pos, rot));

  tube(0.62, [ 0.24, 0.52, 0], [0, 0, -0.62]);   // top tube
  tube(0.60, [ 0.05, 0.38, 0], [0, 0,  0.75]);   // down tube
  tube(0.44, [ 0.44, 0.46, 0], [0, 0,  0.30]);   // seat tube
  tube(0.52, [ 0.60, 0.40, 0], [0, 0, -0.42]);   // rear stay
  tube(0.56, [-0.30, 0.52, 0], [0, 0,  0.34]);   // fork

  g.add(mesh(new THREE.BoxGeometry(0.16, 0.03, 0.05), body, [0.50, 0.70, 0]));   // seat
  g.add(mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.30, 8), body,
             [-0.16, 0.72, 0], [Math.PI / 2, 0, 0]));                             // handlebar

  // The U-lock, clamped on the rear wheel — emissive, this is the actual product
  const lock = new THREE.Group();
  lock.add(mesh(new THREE.TorusGeometry(0.15, 0.028, 10, 24, Math.PI), accent, [0, 0.06, 0]));
  lock.add(mesh(new THREE.BoxGeometry(0.32, 0.055, 0.055), accent, [0, 0.04, 0]));
  lock.position.set(0.52, 0.34, 0.06);
  g.add(lock);

  return g;
}

// ---------------------------------------------------------------------------
// Trading platform — no physical form exists, so: a 3D candlestick chart.
// ---------------------------------------------------------------------------
export function buildTrading(accentHex) {
  const { body, accent } = makeMaterials(accentHex);
  const g = new THREE.Group();

  // Deterministic series — no randomness, so the shape is identical every boot.
  const candles = [
    { base: 0.10, h: 0.22, up: true  },
    { base: 0.18, h: 0.30, up: true  },
    { base: 0.40, h: 0.20, up: false },
    { base: 0.34, h: 0.34, up: true  },
    { base: 0.56, h: 0.26, up: true  },
    { base: 0.70, h: 0.22, up: false },
    { base: 0.62, h: 0.40, up: true  },
  ];

  const pts = [];
  candles.forEach((c, i) => {
    const x = (i - (candles.length - 1) / 2) * 0.19;
    const mid = c.base + c.h / 2;

    g.add(mesh(new THREE.BoxGeometry(0.12, c.h, 0.12), c.up ? accent : body, [x, mid, 0]));
    g.add(mesh(new THREE.CylinderGeometry(0.008, 0.008, c.h + 0.14, 6), body, [x, mid, 0]));

    pts.push(new THREE.Vector3(x, c.base + c.h, 0.14));
  });

  // Ribbon threading through the closes
  const curve = new THREE.CatmullRomCurve3(pts);
  g.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 64, 0.014, 8, false), accent));

  return g;
}

export const BUILDERS = {
  kaira: buildKaira,
  bikelock: buildBikeLock,
  trading: buildTrading,
};
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/shapes.test.mjs`
Expected: PASS — all tests passing.

If the `largest dimension normalizes to exactly TILE_SIZE` or `normalizes centred on origin` test fails for any builder, the bug is in `normalizeToTile`, not the builder — the builders intentionally emit arbitrary raw scales and offsets.

- [ ] **Step 5: Task complete — do NOT commit**

Report files created: `exhibit/shapes.js`, `tests/shapes.test.mjs`.

---

### Task 4: STL loading and normalization for the robo cage

**Files:**
- Create: `exhibit/cage.js`
- Test: `tests/cage.test.mjs`

**Interfaces:**
- Consumes: `TILE_SIZE`, `normalizeToTile`, `makeMaterials` from `exhibit/shapes.js` (Task 3).
- Produces, exported from `exhibit/cage.js`:
  - `buildCageFromGeometry(geometry, accentHex) -> THREE.Group` — synchronous, pure, testable in Node.
  - `loadCage(accentHex, url) -> Promise<THREE.Group>` — browser-only, wraps `STLLoader`. Defaults `url` to `./models/Blender_Version_cage.stl`.

Splitting the pure geometry transform from the async fetch is what makes the hard part testable without a browser. `buildCageFromGeometry` gets real tests; `loadCage` is a thin wrapper with no logic worth testing.

Known STL facts, verified: binary, 13,632 triangles, bounds 17.0 × 11.1 × 16.0, origin **not** centred (Y spans −2.5 to 8.6).

- [ ] **Step 1: Write the failing test**

Create `tests/cage.test.mjs`. It parses the real STL with a minimal inline binary reader so the test needs no browser and no loader addon:

```javascript
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from '../exhibit/vendor/three/three.module.js';
import { buildCageFromGeometry } from '../exhibit/cage.js';
import { TILE_SIZE } from '../exhibit/shapes.js';

// Minimal binary-STL reader, test-only — mirrors what STLLoader does in browser.
function readBinarySTL(path) {
  const buf = readFileSync(path);
  const tris = buf.readUInt32LE(80);
  const pos = new Float32Array(tris * 9);
  for (let i = 0; i < tris; i++) {
    const o = 84 + i * 50;
    for (let v = 0; v < 3; v++) {
      for (let c = 0; c < 3; c++) {
        pos[i * 9 + v * 3 + c] = buf.readFloatLE(o + 12 + v * 12 + c * 4);
      }
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.computeVertexNormals();
  return { geo, tris };
}

const STL = 'exhibit/models/Blender_Version_cage.stl';

test('source STL has the expected verified triangle count', () => {
  assert.equal(readBinarySTL(STL).tris, 13632);
});

test('cage normalizes to TILE_SIZE on its largest dimension, centred on origin', () => {
  const { geo } = readBinarySTL(STL);
  const g = buildCageFromGeometry(geo, '#c084fc');

  const box = new THREE.Box3().setFromObject(g);
  const size = new THREE.Vector3(); box.getSize(size);
  const centre = new THREE.Vector3(); box.getCenter(centre);

  // Source bounds are 17.0 x 11.1 x 16.0, so X is the largest dimension.
  const largest = Math.max(size.x, size.y, size.z);
  assert.ok(Math.abs(largest - TILE_SIZE) < 1e-3, `largest dim ${largest} != ${TILE_SIZE}`);
  assert.ok(centre.length() < 1e-3, `centre off origin by ${centre.length()} — raw STL Y spans -2.5..8.6, it must be recentred`);
});

test('cage keeps its real proportions after normalization', () => {
  const { geo } = readBinarySTL(STL);
  const g = buildCageFromGeometry(geo, '#c084fc');
  const size = new THREE.Vector3();
  new THREE.Box3().setFromObject(g).getSize(size);

  // Source bounds 17.0 x 11.1 x 16.0 -> aspect must be preserved (uniform scale).
  assert.ok(Math.abs(size.x / size.y - 17.0 / 11.1) < 0.05, `x/y aspect drifted: ${size.x / size.y}`);
  assert.ok(Math.abs(size.z / size.y - 16.0 / 11.1) < 0.05, `z/y aspect drifted: ${size.z / size.y}`);
});

test('cage has computed vertex normals', () => {
  const { geo } = readBinarySTL(STL);
  const g = buildCageFromGeometry(geo, '#c084fc');
  let checked = 0;
  g.traverse(o => {
    if (o.isMesh) {
      assert.ok(o.geometry.getAttribute('normal'), 'mesh has no normal attribute');
      checked++;
    }
  });
  assert.ok(checked > 0, 'no meshes found in cage group');
});

test('cage uses the accent colour', () => {
  const { geo } = readBinarySTL(STL);
  const g = buildCageFromGeometry(geo, '#c084fc');
  let found = false;
  g.traverse(o => {
    if (o.isMesh && o.material?.emissive?.getHexString() === 'c084fc') found = true;
  });
  assert.ok(found, 'accent colour not applied to cage');
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/cage.test.mjs`
Expected: FAIL — `Cannot find module '../exhibit/cage.js'`

- [ ] **Step 3: Write `exhibit/cage.js`**

```javascript
import * as THREE from 'three';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { normalizeToTile, makeMaterials } from './shapes.js';

export const CAGE_URL = './models/Blender_Version_cage.stl';

/**
 * Pure, synchronous: raw STL geometry -> a normalized, materialized Group.
 * Kept separate from loadCage() so it is testable without a browser.
 */
export function buildCageFromGeometry(geometry, accentHex) {
  const geo = geometry.clone();

  // The exporter's facet normals are unreliable; recompute for correct shading.
  geo.computeVertexNormals();

  const { accent } = makeMaterials(accentHex);

  // The cage is a lattice — the whole object reads best as the accent, which
  // is also why it needs no separate body material.
  const m = new THREE.Mesh(geo, accent);

  const g = new THREE.Group();
  g.add(m);

  // Source origin is NOT centred (Y spans -2.5..8.6); normalizeToTile fixes
  // both the offset and the scale.
  return normalizeToTile(g);
}

/** Browser-only. Thin wrapper around STLLoader. */
export function loadCage(accentHex, url = CAGE_URL) {
  return new Promise((resolve, reject) => {
    new STLLoader().load(
      url,
      (geometry) => {
        try { resolve(buildCageFromGeometry(geometry, accentHex)); }
        catch (err) { reject(err); }
      },
      undefined,
      (err) => reject(new Error(`failed to load STL at ${url}: ${err?.message ?? err}`)),
    );
  });
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/cage.test.mjs`
Expected: PASS — 5 tests passing.

Note: this test file imports `exhibit/cage.js`, which imports the bare specifier `'three'`. Node resolves that only if Step 5 is done first — if you see `Cannot find package 'three'`, do Step 5 then re-run.

- [ ] **Step 5: Add the Node import map so bare `'three'` resolves in tests**

Browsers use the `<script type="importmap">` in `index.html`. Node needs its own mapping. Create `package.json` at the repo root **only if one does not already exist** — check first with `ls package.json`. If it exists, merge the `imports` key into it instead of overwriting.

```json
{
  "name": "kaira-exhibit",
  "private": true,
  "type": "module",
  "imports": {
    "three": "./exhibit/vendor/three/three.module.js",
    "three/addons/*": "./exhibit/vendor/three/addons/*"
  }
}
```

Node's `imports` field requires the `#` prefix for subpath imports, which does not apply to bare specifiers. If `node --test` still cannot resolve `'three'` after adding this, use the documented fallback instead: change the two import lines at the top of `exhibit/cage.js` and `exhibit/shapes.js` to relative paths —

```javascript
import * as THREE from './vendor/three/three.module.js';
import { STLLoader } from './vendor/three/addons/loaders/STLLoader.js';
```

— and delete the `"three"` and `"three/addons/"` entries from the import map in `index.html`. Relative paths work identically in both Node and the browser. **Do not** rewrite imports inside `exhibit/vendor/` — the vendored addons must keep their bare `'three'` imports, which is why the `index.html` import map keeps the `"three"` entry regardless.

- [ ] **Step 6: Re-run the full test suite**

Run: `node --test`
Expected: PASS — all four test files green.

- [ ] **Step 7: Task complete — do NOT commit**

Report files created: `exhibit/cage.js`, `tests/cage.test.mjs`, and `package.json` (or the relative-import fallback, stating which was used).

---

### Task 5: Scene, arc layout, render loop

**Files:**
- Create: `exhibit/scene.js`
- Modify: `exhibit/main.js` (created here for the first time)
- Test: `tests/layout.test.mjs`

**Interfaces:**
- Consumes: `BUILDERS`, `TILE_SIZE`, `normalizeToTile` from `exhibit/shapes.js`; `loadCage` from `exhibit/cage.js`; `validateProjects` from `exhibit/content.js`.
- Produces, exported from `exhibit/scene.js`:
  - `arcPositions(count, radius = 10, gap = 2.6) -> {x, y, z}[]` — pure, testable
  - `createScene(canvas) -> { scene, camera, renderer, composer, render(t), resize() }`
  - `BLOOM_ENABLED` — boolean constant, the kill-switch from the spec

- [ ] **Step 1: Write the failing test**

Create `tests/layout.test.mjs`:

```javascript
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { arcPositions } from '../exhibit/scene.js';

import { TILE_SIZE } from '../exhibit/shapes.js';

test('places the requested number of tiles', () => {
  assert.equal(arcPositions(4).length, 4);
});

test('is symmetric about x=0', () => {
  const sum = arcPositions(4).reduce((a, q) => a + q.x, 0);
  assert.ok(Math.abs(sum) < 1e-9, `not centred, sum of x = ${sum}`);
});

test('is ordered left to right', () => {
  const p = arcPositions(4);
  for (let i = 1; i < p.length; i++) {
    assert.ok(p[i].x > p[i - 1].x, `tile ${i} is not right of ${i - 1}`);
  }
});

test('curves away from the camera at the edges', () => {
  const p = arcPositions(4);
  const middle = (p[1].z + p[2].z) / 2;
  assert.ok(p[0].z < middle, 'left edge should sit further back than the centre');
  assert.ok(p[3].z < middle, 'right edge should sit further back than the centre');
});

test('spacing clears TILE_SIZE so normalized objects cannot overlap', () => {
  const p = arcPositions(4);
  for (let i = 1; i < p.length; i++) {
    const gap = p[i].x - p[i - 1].x;
    assert.ok(gap > TILE_SIZE, `tiles ${i - 1} and ${i} gap ${gap} <= TILE_SIZE ${TILE_SIZE}`);
  }
});

test('spacing still clears TILE_SIZE if a tile is dropped (STL load failure)', () => {
  for (const n of [1, 2, 3, 4]) {
    const p = arcPositions(n);
    for (let i = 1; i < p.length; i++) {
      assert.ok(p[i].x - p[i - 1].x > TILE_SIZE, `count ${n}: tiles too close`);
    }
  }
});

test('a single tile sits dead centre', () => {
  const [only] = arcPositions(1);
  assert.ok(Math.abs(only.x) < 1e-9);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/layout.test.mjs`
Expected: FAIL — `Cannot find module '../exhibit/scene.js'`

- [ ] **Step 3: Write `exhibit/scene.js`**

```javascript
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

// ponytail: bloom is the one post-processing indulgence — it is what makes the
// emissive accents read as "glowing" on a dark exhibit screen. Flip to false if
// the fair machine cannot hold 60fps; everything still renders correctly.
export const BLOOM_ENABLED = true;

/**
 * Positions for `count` tiles along a shallow arc, symmetric about x=0,
 * curving away from the camera at the edges. Pure — no THREE dependency.
 *
 * Spacing is a fixed GAP per tile rather than a fixed total spread, so
 * dropping a tile (e.g. the STL fails to load) tightens the arc instead of
 * flinging the survivors to the screen edges.
 *
 * GAP must exceed TILE_SIZE (2.0) or normalized objects collide.
 */
export function arcPositions(count, radius = 10, gap = 2.6) {
  return Array.from({ length: count }, (_, i) => {
    const x = (i - (count - 1) / 2) * gap;
    const z = -(radius - Math.sqrt(Math.max(radius * radius - x * x, 0)));
    return { x, y: 0, z };
  });
}

export function createScene(canvas) {
  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0x06080d, 12, 26);

  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  camera.position.set(0, 0.6, 8.4);
  camera.lookAt(0, 0, 0);

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;

  scene.add(new THREE.HemisphereLight(0x8fb4ff, 0x0a0c12, 1.1));

  const key = new THREE.DirectionalLight(0xffffff, 2.0);
  key.position.set(4, 6, 6);
  scene.add(key);

  const rim = new THREE.DirectionalLight(0x6ea8ff, 1.2);
  rim.position.set(-5, 2, -4);
  scene.add(rim);

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  if (BLOOM_ENABLED) {
    composer.addPass(new UnrealBloomPass(
      new THREE.Vector2(window.innerWidth, window.innerHeight),
      0.7,   // strength
      0.5,   // radius
      0.2,   // threshold — low, so only the emissives bloom
    ));
  }
  composer.addPass(new OutputPass());

  function resize() {
    const w = window.innerWidth;
    const h = window.innerHeight;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
    composer.setSize(w, h);
  }

  function render() {
    composer.render();
  }

  resize();
  window.addEventListener('resize', resize);

  return { scene, camera, renderer, composer, render, resize };
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `node --test tests/layout.test.mjs`
Expected: PASS — 6 tests passing

Note: only `arcPositions` is exercised. `createScene` touches `window` and WebGL and is verified in the browser at Step 6.

- [ ] **Step 5: Write `exhibit/main.js`**

```javascript
import * as THREE from 'three';
import { validateProjects } from './content.js';
import { BUILDERS, normalizeToTile } from './shapes.js';
import { loadCage } from './cage.js';
import { createScene, arcPositions } from './scene.js';

const canvas = document.getElementById('scene');
const labelsEl = document.getElementById('labels');
const bootErrorEl = document.getElementById('boot-error');

function fatal(message) {
  bootErrorEl.textContent = `Exhibit failed to start\n\n${message}`;
  bootErrorEl.hidden = false;
  console.error(message);
}

async function boot() {
  const res = await fetch('./projects.json');
  if (!res.ok) throw new Error(`could not load projects.json (HTTP ${res.status})`);
  const projects = validateProjects(await res.json());

  const { scene, camera, render } = createScene(canvas);

  const tiles = [];
  for (const p of projects) {
    let obj = null;
    if (p.shape === 'cage') {
      try {
        obj = await loadCage(p.accent);
      } catch (err) {
        // Spec: one missing tile beats a black screen at a fair.
        console.error(`skipping "${p.id}": ${err.message}`);
        continue;
      }
    } else {
      obj = normalizeToTile(BUILDERS[p.shape](p.accent));
    }

    const pivot = new THREE.Group();
    pivot.add(obj);
    scene.add(pivot);

    const label = document.createElement('div');
    label.className = 'label';
    label.textContent = p.name;
    labelsEl.appendChild(label);

    tiles.push({ project: p, pivot, obj, label, spin: 0.12 + tiles.length * 0.035 });
  }

  if (tiles.length === 0) throw new Error('no tiles could be built');

  // Fixed per-tile gap: if the cage STL failed above, the arc tightens rather
  // than flinging the three survivors to the screen edges.
  const layout = arcPositions(tiles.length);
  tiles.forEach((t, i) => {
    t.home = new THREE.Vector3(layout[i].x, layout[i].y, layout[i].z);
    t.pivot.position.copy(t.home);
    t.phase = i * 1.7;
  });

  const projected = new THREE.Vector3();

  function updateLabels() {
    for (const t of tiles) {
      projected.copy(t.pivot.position);
      projected.y -= 1.35;
      projected.project(camera);
      t.label.style.left = `${(projected.x * 0.5 + 0.5) * window.innerWidth}px`;
      t.label.style.top = `${(-projected.y * 0.5 + 0.5) * window.innerHeight}px`;
    }
  }

  const clock = new THREE.Clock();

  function frame() {
    const dt = clock.getDelta();
    const t = clock.getElapsedTime();

    for (const tile of tiles) {
      tile.obj.rotation.y += dt * tile.spin;
      tile.pivot.position.y = tile.home.y + Math.sin(t * 0.6 + tile.phase) * 0.09;
    }

    camera.position.x = Math.sin(t * 0.12) * 0.35;
    camera.position.y = 0.6 + Math.sin(t * 0.17) * 0.12;
    camera.lookAt(0, 0, 0);

    updateLabels();
    render();
    requestAnimationFrame(frame);
  }

  frame();

  // Exposed for Task 6 (interaction) to attach to.
  window.__exhibit = { scene, camera, tiles };
}

boot().catch(err => fatal(err.message));
```

- [ ] **Step 6: Verify in the browser**

Run:

```bash
python3 -m http.server 8000 --directory exhibit
```

Then in another terminal:

```bash
chromium http://localhost:8000
```

Expected on screen: four objects in a shallow arc, each slowly rotating and bobbing, each with its name beneath it, glowing accents against a near-black background. No red error overlay.

If the red `Exhibit failed to start` overlay appears, its text names the exact problem — read it before changing anything.

- [ ] **Step 7: Task complete — do NOT commit**

Report files created: `exhibit/scene.js`, `exhibit/main.js`, `tests/layout.test.mjs`.

---

### Task 6: Tap interaction, detail panel, idle reset

**Files:**
- Create: `exhibit/interaction.js`
- Create: `exhibit/detail.js`
- Modify: `exhibit/main.js` — replace the `window.__exhibit` line at the end of `boot()`
- Test: `tests/interaction.test.mjs`

**Interfaces:**
- Consumes: the `tiles` array from Task 5, where each tile is `{ project, pivot, obj, label, spin, home, phase }`.
- Produces:
  - `exhibit/detail.js`: `renderDetail(project) -> string` (HTML string), and `mountDetail(project, containerEl)`
  - `exhibit/interaction.js`: `createIdleTimer(ms, onIdle) -> { poke(), stop(), isIdle() }`, and `attachInteraction({ canvas, camera, tiles, onSelect, onBack, backEl }) -> { pick(clientX, clientY) }` — `backEl` is required and is the `#back` button element

- [ ] **Step 1: Write the failing test**

Create `tests/interaction.test.mjs`:

```javascript
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createIdleTimer } from '../exhibit/interaction.js';
import { renderDetail } from '../exhibit/detail.js';

const project = {
  id: 'kaira', shape: 'kaira', name: 'KAIRA',
  tagline: 'A tagline here', accent: '#4da6ff',
  body: ['First paragraph.', 'Second paragraph.'],
  tech: ['Python', 'ROS'], team: ['Alex', 'Sam'],
  images: ['images/kaira-1.jpg'],
};

test('renderDetail includes name, tagline and every paragraph', () => {
  const html = renderDetail(project);
  assert.match(html, /KAIRA/);
  assert.match(html, /A tagline here/);
  assert.match(html, /First paragraph\./);
  assert.match(html, /Second paragraph\./);
});

test('renderDetail lists every tech and team entry', () => {
  const html = renderDetail(project);
  for (const t of [...project.tech, ...project.team]) {
    assert.ok(html.includes(t), `missing "${t}"`);
  }
});

test('renderDetail escapes HTML so content cannot break the page', () => {
  const html = renderDetail({ ...project, name: '<img src=x onerror=alert(1)>' });
  assert.ok(!html.includes('<img src=x'), 'raw HTML was injected unescaped');
  assert.match(html, /&lt;img/);
});

test('renderDetail emits an onerror handler so broken images hide themselves', () => {
  assert.match(renderDetail(project), /onerror/);
});

test('renderDetail omits the images section entirely when there are none', () => {
  const html = renderDetail({ ...project, images: [] });
  assert.ok(!html.includes('<img'), 'rendered an img tag with no images');
});

test('idle timer fires after the timeout', async () => {
  let fired = 0;
  const timer = createIdleTimer(30, () => { fired++; });
  await new Promise(r => setTimeout(r, 70));
  assert.equal(fired, 1);
  timer.stop();
});

test('poke() postpones the idle callback', async () => {
  let fired = 0;
  const timer = createIdleTimer(60, () => { fired++; });
  await new Promise(r => setTimeout(r, 40));
  timer.poke();
  await new Promise(r => setTimeout(r, 40));
  assert.equal(fired, 0, 'fired despite being poked before the timeout');
  await new Promise(r => setTimeout(r, 40));
  assert.equal(fired, 1);
  timer.stop();
});

test('stop() prevents the callback entirely', async () => {
  let fired = 0;
  const timer = createIdleTimer(30, () => { fired++; });
  timer.stop();
  await new Promise(r => setTimeout(r, 70));
  assert.equal(fired, 0);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/interaction.test.mjs`
Expected: FAIL — `Cannot find module '../exhibit/interaction.js'`

- [ ] **Step 3: Write `exhibit/detail.js`**

```javascript
const esc = (s) => String(s)
  .replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;');

export function renderDetail(project) {
  const paras = project.body.map(p => `<p>${esc(p)}</p>`).join('');
  const tech = project.tech.map(t => `<li>${esc(t)}</li>`).join('');
  const team = project.team.map(t => `<li>${esc(t)}</li>`).join('');

  // Durability: a missing image hides itself rather than showing a broken icon.
  const imgs = project.images
    .map(src => `<img src="${esc(src)}" alt="" onerror="this.style.display='none'">`)
    .join('');

  return [
    `<h1>${esc(project.name)}</h1>`,
    `<div class="tagline">${esc(project.tagline)}</div>`,
    paras,
    tech ? `<h2>Built with</h2><ul>${tech}</ul>` : '',
    team ? `<h2>Team</h2><ul>${team}</ul>` : '',
    imgs,
  ].join('');
}

export function mountDetail(project, containerEl) {
  containerEl.innerHTML = renderDetail(project);
  containerEl.scrollTop = 0;
}
```

- [ ] **Step 4: Write `exhibit/interaction.js`**

```javascript
import * as THREE from 'three';

/** Idle timer. Pure JS, no DOM — testable in Node. */
export function createIdleTimer(ms, onIdle) {
  let id = null;
  let idle = false;

  const arm = () => {
    id = setTimeout(() => { idle = true; onIdle(); }, ms);
    if (typeof id?.unref === 'function') id.unref();   // don't hold Node's event loop open in tests
  };

  arm();

  return {
    poke() { if (id) clearTimeout(id); idle = false; arm(); },
    stop()  { if (id) clearTimeout(id); id = null; },
    isIdle() { return idle; },
  };
}

/**
 * Wires tap-to-select. Uses invisible oversized hit spheres rather than the
 * visible geometry — the cage is a lattice and would otherwise be nearly
 * impossible to hit with a finger.
 */
export function attachInteraction({ canvas, camera, tiles, onSelect, onBack, backEl }) {
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();

  const hitGeo = new THREE.SphereGeometry(1.35, 12, 10);
  const hitMat = new THREE.MeshBasicMaterial({ visible: false });

  for (const tile of tiles) {
    const hit = new THREE.Mesh(hitGeo, hitMat);
    hit.userData.tile = tile;
    tile.pivot.add(hit);
    tile.hit = hit;
  }

  function pick(clientX, clientY) {
    pointer.x = (clientX / window.innerWidth) * 2 - 1;
    pointer.y = -(clientY / window.innerHeight) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(tiles.map(t => t.hit), false);
    return hits.length ? hits[0].object.userData.tile : null;
  }

  canvas.addEventListener('pointerdown', (e) => {
    const tile = pick(e.clientX, e.clientY);
    if (tile) onSelect(tile);
  });

  backEl.addEventListener('click', onBack);

  return { pick };
}
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `node --test tests/interaction.test.mjs`
Expected: PASS — 8 tests passing

- [ ] **Step 6: Wire it into `exhibit/main.js`**

Replace this line at the end of `boot()`:

```javascript
  // Exposed for Task 6 (interaction) to attach to.
  window.__exhibit = { scene, camera, tiles };
```

with:

```javascript
  const detailEl = document.getElementById('detail');
  const detailContentEl = document.getElementById('detail-content');
  const backEl = document.getElementById('back');

  const FOCUS_POS = new THREE.Vector3(-2.6, 0, 3.2);
  let selected = null;

  function select(tile) {
    selected = tile;
    mountDetail(tile.project, detailContentEl);
    detailEl.hidden = false;
    for (const t of tiles) t.label.style.opacity = '0';
    idle.poke();
  }

  function back() {
    selected = null;
    detailEl.hidden = true;
    for (const t of tiles) t.label.style.opacity = '1';
    idle.poke();
  }

  const idle = createIdleTimer(45_000, () => { if (selected) back(); });

  attachInteraction({ canvas, camera, tiles, onSelect: select, onBack: back, backEl });
  canvas.addEventListener('pointerdown', () => idle.poke());
  backEl.addEventListener('click', () => idle.poke());
```

Then, inside `frame()`, replace the tile loop:

```javascript
    for (const tile of tiles) {
      tile.obj.rotation.y += dt * tile.spin;
      tile.pivot.position.y = tile.home.y + Math.sin(t * 0.6 + tile.phase) * 0.09;
    }
```

with:

```javascript
    for (const tile of tiles) {
      const isSel = tile === selected;
      const target = isSel ? FOCUS_POS : tile.home;

      tile.pivot.position.lerp(target, 1 - Math.pow(0.002, dt));
      tile.pivot.position.y += Math.sin(t * 0.6 + tile.phase) * 0.09 * (isSel ? 0.35 : 1);

      // The 3D never stops moving, even behind the panel.
      tile.obj.rotation.y += dt * (isSel ? 0.22 : tile.spin);

      const wantScale = selected ? (isSel ? 1.15 : 0.72) : 1;
      tile.pivot.scale.lerp(new THREE.Vector3(wantScale, wantScale, wantScale), 1 - Math.pow(0.004, dt));

      tile.label.style.opacity = selected ? '0' : '1';
    }
```

Finally, add these imports at the top of `exhibit/main.js`:

```javascript
import { attachInteraction, createIdleTimer } from './interaction.js';
import { mountDetail } from './detail.js';
```

- [ ] **Step 7: Verify in the browser**

Run:

```bash
python3 -m http.server 8000 --directory exhibit
```

Open `http://localhost:8000` in Chromium and check each of these:

1. Tapping an object moves it left and slides the detail panel in from the right
2. The other three objects shrink and recede, and all labels fade out
3. Every object keeps rotating while the panel is open
4. The Back button returns to the arc and restores the labels
5. Leaving a detail panel open for 45 seconds returns to the arc on its own
6. Nothing scrolls or pinch-zooms when dragging on the canvas

- [ ] **Step 8: Run the full suite**

Run: `node --test`
Expected: PASS — all six test files green.

- [ ] **Step 9: Task complete — do NOT commit**

Report files created: `exhibit/interaction.js`, `exhibit/detail.js`, `tests/interaction.test.mjs`; modified: `exhibit/main.js`.

---

### Task 7: Kiosk launch script and fair-day runbook

**Files:**
- Create: `exhibit/run.sh`
- Create: `exhibit/README.md`

**Interfaces:**
- Consumes: the finished exhibit from Tasks 1–6.
- Produces: nothing consumed by later tasks. This is the last task.

There is no test step here — this task produces an operator script and prose. Its verification is running it.

- [ ] **Step 1: Write `exhibit/run.sh`**

```bash
#!/usr/bin/env bash
# Launch the fair exhibit kiosk. Run from anywhere.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8000}"

BROWSER=""
for candidate in chromium google-chrome-stable google-chrome; do
  if command -v "$candidate" >/dev/null 2>&1; then BROWSER="$candidate"; break; fi
done

if [ -z "$BROWSER" ]; then
  echo "No Chromium/Chrome found. Install chromium, or open http://localhost:$PORT manually." >&2
fi

python3 -m http.server "$PORT" --directory "$DIR" >/dev/null 2>&1 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT

# Give the server a moment to bind before pointing the browser at it.
for _ in $(seq 1 20); do
  if curl -sf "http://localhost:$PORT/projects.json" >/dev/null 2>&1; then break; fi
  sleep 0.2
done

echo "Exhibit serving at http://localhost:$PORT"

if [ -n "$BROWSER" ]; then
  "$BROWSER" \
    --kiosk \
    --incognito \
    --noerrdialogs \
    --disable-infobars \
    --disable-session-crashed-bubble \
    --disable-features=TranslateUI \
    --autoplay-policy=no-user-gesture-required \
    "http://localhost:$PORT"
else
  wait $SERVER_PID
fi
```

- [ ] **Step 2: Make it executable and run it**

```bash
chmod +x exhibit/run.sh
./exhibit/run.sh
```

Expected: Chromium opens fullscreen with no browser chrome, showing the four-object arc. Pressing the keyboard's exit combination or closing the window also stops the server (via the `trap`).

- [ ] **Step 3: Write `exhibit/README.md`**

````markdown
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

## Fair-day checklist

1. Run `./run.sh` and confirm all four objects appear
2. Tap each object, confirm its detail page opens and Back works
3. Leave a detail page open 45 seconds, confirm it resets on its own
4. Disconnect the network entirely and reload — it must behave identically
5. Check the screen at the actual viewing distance; labels should be readable

## If something goes wrong

**Red "Exhibit failed to start" screen** — the message names the exact problem,
usually a malformed `projects.json`. Fix and reload.

**One object is missing** — the STL failed to load. The other three still work.
Check `exhibit/models/Blender_Version_cage.stl` exists.

**Choppy animation** — open `scene.js` and set `BLOOM_ENABLED = false`, reload.
Costs the glow, restores the framerate.

**Black screen** — the machine's browser may lack WebGL. Check
`chrome://gpu`. This is the one failure with no in-page fallback, so test on
the actual fair machine before the day.

## Tests

```bash
node --test
```

Stdlib only — no test framework installed.

## What this is not

This exhibit shares a repository with KAIRA but runs none of it. No microphone,
no camera, no speech recognition, no face recognition, no ZMQ, no Gemini API,
no network calls. It is a static page.
````

- [ ] **Step 4: Final full verification**

```bash
node --test
```

Expected: all six test files pass.

Then run `./exhibit/run.sh` and walk the fair-day checklist in the README end to end.

- [ ] **Step 5: Task complete — do NOT commit**

Report files created: `exhibit/run.sh`, `exhibit/README.md`.

Then remind the user: the exhibit is functionally complete, but `projects.json`
still contains placeholder copy for all four projects and no images. That copy
is the remaining critical-path item before the fair, and it needs no code
changes — only edits to `projects.json` and files dropped into `exhibit/images/`.

---

## Appendix: verified facts

Confirmed by inspection during planning, so no task needs to re-derive them:

- Three.js latest is **0.185.1**; `build/three.module.js` (650 KB) imports from `build/three.core.js` (1.4 MB) — **both required**
- `EffectComposer` pulls in `Pass.js`, `MaskPass.js`, `ShaderPass.js`, `CopyShader.js`
- `UnrealBloomPass` pulls in `Pass.js`, `CopyShader.js`, `LuminosityHighPassShader.js`
- `OutputPass` pulls in `Pass.js`, `OutputShader.js`
- `STLLoader` imports from `'three'` only — no further addon deps
- All addons use the bare specifier `'three'`, hence the import map
- Three.js geometry construction **works headless under `node --test`** — verified; only the renderer needs a canvas
- `references/Blender_Version_cage.stl`: binary STL, 681,684 bytes, 13,632 triangles, bounds 17.0 × 11.1 × 16.0, **origin not centred** (Y spans −2.5 to 8.6)
- Available on this machine: `node` v26.4.0, `npm` 12.0.1, `python3`, `chromium`, `google-chrome-stable`

### Layout maths, verified by simulation during planning

`normalizeToTile` and `arcPositions` were run against representative geometry before this plan was written. Results:

| Object | Raw bounds | Normalized bounds |
|---|---|---|
| bicycle (wide, short) | 1.79 × 0.75 × 0.07 | **2.000** × 0.838 × 0.074 |
| KAIRA (tall, narrow) | 0.59 × 0.82 × 0.68 | 1.436 × **2.000** × 1.659 |

- Largest dimension lands on `TILE_SIZE` to within 1e-4; centre offset ~1e-17; aspect ratio preserved in both cases.
- Arc gaps are a constant 2.6 at every tile count (1–4), clearing the 2.0 max footprint with margin.
- Edge tiles sit at z = −0.792 against a centre of z = −0.085, so the arc visibly curves away.
- Widest half-extent the camera must frame: **4.90 units**. At FOV 42° on a 16:9 viewport the horizontal half-angle is ~34.3°, requiring ~7.2 units of distance; the camera sits 8.4 back with edge tiles a further 0.79 away, so it fits with margin.

**Why this matters:** normalizing on *height* instead of largest dimension scales the bicycle to 4.77 units wide — wider than the entire tile gap. That bug was caught and corrected during planning; do not "simplify" `normalizeToTile` back to height-based scaling.
