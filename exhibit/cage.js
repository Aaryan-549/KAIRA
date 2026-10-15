// Relative imports, not bare 'three' — see the note in shapes.js.
import * as THREE from './vendor/three/three.module.js';
import { normalizeToTile, makeMaterials } from './shapes.js';

// STLLoader is imported lazily inside loadCage() rather than at module scope.
// The vendored addon imports the bare specifier 'three', which the browser
// resolves via the import map in index.html but Node cannot resolve at all.
// Keeping it lazy means `node --test` can import this module to exercise the
// pure buildCageFromGeometry() path without ever touching the loader.

export const CAGE_URL = './models/Blender_Version_cage.stl';

/**
 * Pure, synchronous: raw STL geometry -> a normalized, materialized Group.
 * Kept separate from loadCage() so it is testable without a browser.
 */
export function buildCageFromGeometry(geometry, accentHex) {
  const geo = geometry.clone();

  // The exporter's facet normals are unreliable; recompute for correct shading.
  geo.computeVertexNormals();

  const { tinted } = makeMaterials(accentHex);

  // Body material with a faint accent glow, NOT the full accent material.
  // The cage is a large solid-ish mesh: making all of it emissive causes the
  // bloom pass to render it as a featureless white slab with no visible
  // lattice geometry — confirmed on screen during implementation.
  const m = new THREE.Mesh(geo, tinted);

  const g = new THREE.Group();
  g.add(m);

  // Source origin is NOT centred (Y spans -2.5..8.6); normalizeToTile fixes
  // both the offset and the scale.
  return normalizeToTile(g);
}

/** Browser-only. Thin wrapper around STLLoader. */
export async function loadCage(accentHex, url = CAGE_URL) {
  const { STLLoader } = await import('./vendor/three/addons/loaders/STLLoader.js');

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
