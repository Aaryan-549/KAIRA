// Relative imports, not bare 'three' — see the note in shapes.js.
import * as THREE from './vendor/three/three.module.js';

// The postprocessing addons are imported lazily inside createScene() for the
// same reason as STLLoader in cage.js: they import the bare specifier 'three',
// which the browser resolves via the import map but Node cannot. Keeping them
// lazy lets `node --test` import this module to test arcPositions().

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
 * gap must exceed TILE_SIZE (2.0) or normalized objects collide.
 */
export function arcPositions(count, radius = 10, gap = 2.6) {
  return Array.from({ length: count }, (_, i) => {
    const x = (i - (count - 1) / 2) * gap;
    return { x, y: 0, z: -(radius - Math.sqrt(Math.max(radius * radius - x * x, 0))) };
  });
}

const BG = 0x05070d;
const HUD_CYAN = 0x2f7fd0;

/**
 * The HUD backdrop: a receding grid floor and ceiling that give the scene
 * depth and motion parallax. Kept dim and below the bloom threshold so the
 * grid never glows — only the objects' accents do.
 *
 * Crisp HUD framing (corner brackets, rules, scanline) is DOM, not 3D — see
 * #hud in index.html. Lines drawn in CSS stay pixel-sharp at any resolution,
 * where 3D lines would alias against the rotating geometry.
 */
/**
 * The PLEX wordmark, drawn into a 2D canvas and mapped onto a plane placed
 * behind the objects.
 *
 * Deliberately 3D rather than a DOM layer: the canvas is opaque, so a DOM
 * element behind it would never show, and putting it in the #hud overlay would
 * float the text *over* the models. As a plane in the scene it sits correctly
 * in depth and the existing fog fades it for free.
 *
 * No font file is loaded — a system serif keeps it self-contained, matching the
 * PLEX banner's typography closely enough at this size and opacity.
 */
function buildWordmark() {
  const W = 2048, H = 1024;
  const c = document.createElement('canvas');
  c.width = W; c.height = H;
  const x = c.getContext('2d');

  x.textAlign = 'center';
  x.textBaseline = 'middle';

  x.fillStyle = 'rgba(238, 228, 199, 0.9)';           // PLEX cream
  // Wordmark and subtitle sit in the upper half of the texture so that, once
  // the plane is raised, the subtitle clears the tops of the models instead of
  // being sliced through by them.
  x.font = `500 ${Math.round(H * 0.44)}px Georgia, "Times New Roman", serif`;
  x.fillText('PLEX', W / 2, H * 0.36);

  x.fillStyle = 'rgba(238, 228, 199, 0.5)';
  x.font = `${Math.round(H * 0.055)}px Georgia, "Times New Roman", serif`;
  // Letterspacing by hand — canvas2d letterSpacing is not universally supported.
  const sub = 'PRODUCT  LED  EXPERIENCE';
  x.fillText(sub.split('').join(' '), W / 2, H * 0.56);

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;

  const plane = new THREE.Mesh(
    new THREE.PlaneGeometry(12, 5.6),
    new THREE.MeshBasicMaterial({
      map: tex,
      transparent: true,
      // Low enough to stay under the bloom threshold (0.38) — the wordmark is
      // a backdrop, not a light source, and must not glow.
      opacity: 0.15,
      depthWrite: false,
      fog: true,
    }),
  );
  plane.position.set(0, 1.5, -7.5);
  return plane;
}

function buildBackdrop() {
  const g = new THREE.Group();

  g.add(buildWordmark());

  // Floor only. A ceiling grid seen this close to edge-on just reads as
  // horizontal banding across the top of the frame.
  const floor = new THREE.GridHelper(44, 44, HUD_CYAN, HUD_CYAN);
  floor.material.transparent = true;
  floor.material.opacity = 0.30;
  floor.material.depthWrite = false;
  floor.position.y = -1.85;
  g.add(floor);

  // Soft pool of light on the floor beneath the arc, so the objects read as
  // standing in a space rather than floating in a void.
  const pool = new THREE.Mesh(
    new THREE.CircleGeometry(9, 48),
    new THREE.MeshBasicMaterial({
      color: 0x0d2440, transparent: true, opacity: 0.55, depthWrite: false,
    }),
  );
  pool.rotation.x = -Math.PI / 2;
  pool.position.y = -1.84;
  g.add(pool);

  return g;
}

export async function createScene(canvas) {
  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(BG, 11, 30);

  // Raised and angled slightly down so the floor grid reads in perspective.
  // At the old eye height the grid was almost edge-on and looked like banding.
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  camera.position.set(0, 1.55, 8.4);
  camera.lookAt(0, 0.1, 0);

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

  scene.add(buildBackdrop());

  const [{ EffectComposer }, { RenderPass }, { UnrealBloomPass }, { OutputPass }] =
    await Promise.all([
      import('./vendor/three/addons/postprocessing/EffectComposer.js'),
      import('./vendor/three/addons/postprocessing/RenderPass.js'),
      import('./vendor/three/addons/postprocessing/UnrealBloomPass.js'),
      import('./vendor/three/addons/postprocessing/OutputPass.js'),
    ]);

  // EffectComposer renders into its OWN target, which does not inherit the
  // renderer's `antialias: true`. Without an explicitly multisampled target,
  // slowly rotating low-poly edges crawl and shimmer — which reads on screen
  // as the whole scene "vibrating". samples: 4 is the fix.
  // HalfFloatType additionally stops the bloom pass banding in dark gradients.
  const dbs = renderer.getDrawingBufferSize(new THREE.Vector2());
  const target = new THREE.WebGLRenderTarget(dbs.width, dbs.height, {
    type: THREE.HalfFloatType,
    samples: 4,
  });

  const composer = new EffectComposer(renderer, target);
  composer.addPass(new RenderPass(scene, camera));
  if (BLOOM_ENABLED) {
    // Tuned on screen: strength 0.7 / threshold 0.2 blew every accent into a
    // white blob and erased the cage's geometry entirely. These values glow
    // without destroying the silhouettes.
    composer.addPass(new UnrealBloomPass(
      new THREE.Vector2(window.innerWidth, window.innerHeight),
      0.55,  // strength
      0.45,  // radius
      0.38,  // threshold — high, so only the brightest accents bloom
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
