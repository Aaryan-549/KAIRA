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
