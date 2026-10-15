// Relative imports, not bare 'three' — see the note in shapes.js.
import * as THREE from './vendor/three/three.module.js';
import { validateProjects } from './content.js';
import { BUILDERS, normalizeToTile } from './shapes.js';
import { loadCage } from './cage.js';
import { createScene, arcPositions } from './scene.js';
import { attachInteraction, createIdleTimer } from './interaction.js';
import { mountDetail } from './detail.js';
import { probe as probeVoice, createVoice } from './voice.js';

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

  const { scene, camera, render } = await createScene(canvas);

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
    // Name lives in its own span so the voice module can append a badge below
    // it without clobbering the text.
    const name = document.createElement('span');
    name.className = 'label-name';
    name.textContent = p.name;
    label.appendChild(name);
    labelsEl.appendChild(label);

    tiles.push({ project: p, pivot, obj, label, spin: 0.12 + tiles.length * 0.035 });
  }

  if (tiles.length === 0) throw new Error('no tiles could be built');

  // Fixed per-tile gap: if the cage STL failed above, the arc tightens rather
  // than flinging the three survivors to the screen edges.
  const layout = arcPositions(tiles.length);
  tiles.forEach((t, i) => {
    t.home = new THREE.Vector3(layout[i].x, layout[i].y, layout[i].z);
    // `base` is the smoothed position the lerp drives. The floating bob is
    // added on top of it each frame and never written back — see frame().
    t.base = t.home.clone();
    t.pivot.position.copy(t.home);
    t.phase = i * 1.7;
  });

  const projected = new THREE.Vector3();

  function updateLabels() {
    for (const t of tiles) {
      // Project from the tile's fixed home, not its bobbing live position —
      // otherwise the four labels sit at visibly different heights.
      projected.copy(t.home);
      projected.y -= 1.35;
      projected.project(camera);
      const x = (projected.x * 0.5 + 0.5) * window.innerWidth;
      const y = (-projected.y * 0.5 + 0.5) * window.innerHeight;
      // transform, not left/top: left/top dirties layout every frame and snaps
      // to whole pixels, which shows up as jitter. A transform composites on
      // the GPU at subpixel precision.
      t.label.style.transform = `translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, 0) translateX(-50%)`;
    }
  }

  // Selection state must be declared before frame() runs — the loop starts
  // immediately below and reads both on its first tick.
  //
  // FOCUS_POS is centred in the screen area the detail panel leaves free.
  // The panel is 46vw, so the free region runs from the left edge to ~54% of
  // the width; at this depth that is world x -4.1..+0.3, centre ≈ -1.9.
  // Sitting it closer (z 3.2) overflowed the left edge and cropped the object.
  const FOCUS_POS = new THREE.Vector3(-1.9, 0, 2.4);
  const RECEDE_Z = 3.0;   // how far unselected tiles drop back behind the panel
  let selected = null;
  const _target = new THREE.Vector3();
  const _scale = new THREE.Vector3();

  // THREE.Timer, not THREE.Clock — Clock is deprecated in 0.185 and logs a
  // warning on every boot.
  const timer = new THREE.Timer();

  function frame() {
    timer.update();
    // Clamp dt: after a tab switch or a dropped frame the raw delta can be
    // hundreds of ms, which makes every eased value lurch in one step.
    const dt = Math.min(timer.getDelta(), 1 / 30);
    const t = timer.getElapsed();

    for (const tile of tiles) {
      const isSel = tile === selected;

      if (isSel) {
        _target.copy(FOCUS_POS);
      } else {
        // Unselected tiles drop back so they read as depth, not clutter.
        _target.copy(tile.home);
        if (selected) _target.z -= RECEDE_Z;
      }

      // Ease `base` toward the target, then add the float on top of it.
      // Adding the bob directly to pivot.position and then lerping FROM that
      // position next frame feeds the oscillation back into the easing — that
      // feedback loop is what made the scene visibly vibrate.
      tile.base.lerp(_target, 1 - Math.pow(0.0015, dt));
      tile.pivot.position.copy(tile.base);
      tile.pivot.position.y += Math.sin(t * 0.55 + tile.phase) * 0.085 * (isSel ? 0.3 : 1);

      // The 3D never stops moving, even behind the panel.
      tile.obj.rotation.y += dt * (isSel ? 0.20 : tile.spin);

      const wantScale = selected ? (isSel ? 1.05 : 0.7) : 1;
      _scale.setScalar(wantScale);
      tile.pivot.scale.lerp(_scale, 1 - Math.pow(0.003, dt));

      tile.label.style.opacity = selected ? '0' : '1';
    }

    camera.position.x = Math.sin(t * 0.12) * 0.32;
    camera.position.y = 1.55 + Math.sin(t * 0.17) * 0.10;
    camera.lookAt(0, 0.1, 0);

    updateLabels();
    render();
    requestAnimationFrame(frame);
  }

  const detailEl = document.getElementById('detail');
  const detailContentEl = document.getElementById('detail-content');
  const backEl = document.getElementById('back');

  // Voice is strictly additive. If the service is not running, `voice` stays
  // null, no button is ever rendered, and the showcase behaves exactly as it
  // does without it.
  let voice = null;
  probeVoice().then(health => {
    if (!health) return;
    const kairaTile = tiles.find(t => t.project.shape === 'kaira');
    if (!kairaTile) return;
    voice = createVoice({ kairaTile });

    // Attract-screen affordance. Without this the voice feature is invisible
    // until a visitor happens to tap KAIRA and notice a button inside a wall of
    // text — at a fair, nobody would ever find it.
    const badge = document.createElement('span');
    badge.className = 'label-badge';
    badge.textContent = 'Ask me anything';
    kairaTile.label.appendChild(badge);

    const hint = document.querySelector('.hud-tag.bottomleft');
    if (hint) hint.textContent = 'TAP A MODULE TO INSPECT · TAP KAIRA TO TALK';

    console.info(`KAIRA voice available (STT ${health.stt_device}, ${health.llm_model})`);
  });

  function select(tile) {
    selected = tile;
    mountDetail(tile.project, detailContentEl);
    if (voice && tile.project.shape === 'kaira') voice.mount(detailContentEl);
    detailEl.hidden = false;
    idle.poke();
  }

  function back() {
    selected = null;
    voice?.cancel();
    detailEl.hidden = true;
    idle.poke();
  }

  // Visitors walk away mid-read; the exhibit must reset itself without staff.
  const idle = createIdleTimer(45_000, () => { if (selected) back(); });

  attachInteraction({ canvas, camera, tiles, onSelect: select, onBack: back, backEl });
  canvas.addEventListener('pointerdown', () => idle.poke());
  backEl.addEventListener('click', () => idle.poke());

  frame();
}

boot().catch(err => fatal(err.message));
