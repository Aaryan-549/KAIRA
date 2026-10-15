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
