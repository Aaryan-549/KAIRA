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
