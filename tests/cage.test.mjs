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
