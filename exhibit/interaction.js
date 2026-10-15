// Relative imports, not bare 'three' — see the note in shapes.js.
import * as THREE from './vendor/three/three.module.js';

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
 * visible geometry — the cage is a lattice and the bike is mostly thin tubes,
 * both of which would otherwise be nearly impossible to hit with a finger.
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
