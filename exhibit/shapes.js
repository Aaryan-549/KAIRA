// Relative, not bare 'three': Node's package.json "imports" field only resolves
// specifiers beginning with '#', so a bare specifier breaks `node --test`.
// Relative paths work identically in Node and the browser. The vendored addons
// under vendor/ keep their bare 'three' imports, resolved by the import map in
// index.html — do not rewrite those.
import * as THREE from './vendor/three/three.module.js';

// The largest dimension every object is scaled to fit — NOT height.
// Equalizing height would blow the wide bicycle up to ~4.7 units across and
// overlap its neighbours in the arc. Do not "simplify" this to height-based.
export const TILE_SIZE = 2.0;

const BODY_COLOR = 0x9aa6b8;

export function makeMaterials(accentHex) {
  const body = new THREE.MeshStandardMaterial({
    color: BODY_COLOR, roughness: 0.55, metalness: 0.35, flatShading: true,
  });
  const accent = new THREE.MeshStandardMaterial({
    color: 0x0a0d14,
    emissive: new THREE.Color(accentHex),
    // Tuned against the bloom pass in scene.js. Higher than ~1.2 and the pass
    // blows the accent into a featureless white blob — verified on screen.
    emissiveIntensity: 1.6,
    roughness: 0.3, metalness: 0.0,
  });
  // Body material carrying a faint accent glow. Used for large objects (the
  // cage lattice) where full-accent emissive would bloom into a solid slab.
  const tinted = new THREE.MeshStandardMaterial({
    color: BODY_COLOR,
    emissive: new THREE.Color(accentHex),
    emissiveIntensity: 0.12,
    roughness: 0.45, metalness: 0.3, flatShading: true,
  });
  return { body, accent, tinted };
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

const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _d = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);

/**
 * A cylinder spanning two points, specified by real joint coordinates rather
 * than a hand-computed length and Euler rotation. Every frame member and limb
 * below uses this — guessing rotations by hand is what made the earlier
 * bicycle frame sit crooked.
 */
const strut = (from, to, r, mat, segments = 8) => {
  _a.set(...from);
  _b.set(...to);
  _d.subVectors(_b, _a);
  const len = _d.length();
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, segments), mat);
  m.position.copy(_a).addScaledVector(_d, 0.5);
  m.quaternion.setFromUnitVectors(UP, _d.clone().normalize());
  return m;
};

/** Ring of small cylinders — wheel hub bolts, actuator detail. */
const boltCircle = (count, radius, boltR, depth, mat) => {
  const g = new THREE.Group();
  for (let i = 0; i < count; i++) {
    const a = (i / count) * Math.PI * 2;
    g.add(mesh(new THREE.CylinderGeometry(boltR, boltR, depth, 6), mat,
      [Math.cos(a) * radius, 0, Math.sin(a) * radius]));
  }
  return g;
};

// ---------------------------------------------------------------------------
// KAIRA — AMP-001-C. Proportions taken from the engineering drawing at
// references/WhatsApp Image 2026-08-14 at 01.54.42.jpeg:
// 1800mm total height, 914mm to drive-module top, Ø482mm drive wheels.
// Built in raw units where 1.0 == 1800mm, then normalized by the caller.
// ---------------------------------------------------------------------------
export function buildKaira(accentHex) {
  const { body, accent, tinted } = makeMaterials(accentHex);
  const g = new THREE.Group();

  // Darker material for tyres, joints and recesses — a single flat body colour
  // across the whole robot flattens the silhouette under bloom.
  const dark = new THREE.MeshStandardMaterial({
    color: 0x39424f, roughness: 0.7, metalness: 0.25, flatShading: true,
  });

  // -- Drive base: chamfered angular housing (0.27 - 0.51) -------------------
  g.add(mesh(new THREE.CylinderGeometry(0.29, 0.35, 0.20, 8), body, [0, 0.40, 0], [0, Math.PI / 8, 0]));
  g.add(mesh(new THREE.CylinderGeometry(0.35, 0.31, 0.09, 8), body, [0, 0.28, 0], [0, Math.PI / 8, 0]));
  // Skirt light strip — reads as a powered machine at floor level.
  g.add(mesh(new THREE.CylinderGeometry(0.352, 0.352, 0.016, 8), accent, [0, 0.315, 0], [0, Math.PI / 8, 0]));

  // -- Drive wheels, Ø0.268 (482/1800) --------------------------------------
  for (const side of [-1, 1]) {
    const wx = side * 0.315;
    const wheel = new THREE.Group();
    wheel.add(mesh(new THREE.CylinderGeometry(0.134, 0.134, 0.075, 22), dark));          // tyre
    wheel.add(mesh(new THREE.CylinderGeometry(0.085, 0.085, 0.082, 22), body));          // rim
    wheel.add(mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.09, 12), dark));           // hub
    const bolts = boltCircle(6, 0.055, 0.011, 0.086, dark);
    wheel.add(bolts);
    wheel.rotation.z = Math.PI / 2;
    wheel.position.set(wx, 0.134, 0);
    g.add(wheel);
  }

  // -- Rear stabilising swivel caster ---------------------------------------
  g.add(strut([0, 0.20, -0.26], [0, 0.075, -0.26], 0.018, dark));
  g.add(mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.038, 14), dark, [0, 0.055, -0.26], [0, 0, Math.PI / 2]));

  // -- Lower chassis (0.51 - 0.63) with emissive battery window -------------
  g.add(mesh(new THREE.CylinderGeometry(0.20, 0.27, 0.15, 8), body, [0, 0.565, 0], [0, Math.PI / 8, 0]));
  // Recessed bay + glowing pack inside it
  g.add(mesh(new THREE.BoxGeometry(0.19, 0.11, 0.03), dark, [0, 0.575, 0.185]));
  g.add(mesh(new THREE.BoxGeometry(0.15, 0.075, 0.02), accent, [0, 0.575, 0.198]));

  // -- Upper torso: tapered faceted shell (0.63 - 0.83) ---------------------
  // Rotated an eighth-turn so a flat face points at the viewer, matching the
  // blueprint's front elevation rather than presenting an edge.
  g.add(mesh(new THREE.CylinderGeometry(0.235, 0.175, 0.21, 8), body, [0, 0.735, 0], [0, Math.PI / 8, 0]));
  // Chest seam and a status strip
  g.add(mesh(new THREE.CylinderGeometry(0.238, 0.238, 0.012, 8), dark, [0, 0.665, 0], [0, Math.PI / 8, 0]));
  g.add(mesh(new THREE.BoxGeometry(0.10, 0.018, 0.02), accent, [0, 0.79, 0.185]));

  // -- Arms: 2-DOF shoulder actuator, upper arm, elbow, forearm, hand -------
  for (const side of [-1, 1]) {
    const sx = side * 0.245;

    // Shoulder actuator assembly — the prominent disc on the drawing
    const sh = new THREE.Group();
    sh.add(mesh(new THREE.CylinderGeometry(0.062, 0.062, 0.07, 16), body));
    sh.add(mesh(new THREE.CylinderGeometry(0.030, 0.030, 0.078, 12), dark));
    sh.add(mesh(new THREE.TorusGeometry(0.046, 0.008, 8, 16), tinted, [0, 0.040, 0], [Math.PI / 2, 0, 0]));
    sh.rotation.z = Math.PI / 2;
    sh.position.set(sx, 0.805, 0);
    g.add(sh);

    // Limb segments placed by joint coordinates, swung clear of the torso —
    // hugging it at the torso radius buried the arms in its own shadow.
    const elbow = [side * 0.310, 0.630, 0.030];
    const wrist = [side * 0.300, 0.487, 0.052];
    g.add(strut([sx, 0.795, 0], elbow, 0.026, body));
    g.add(mesh(new THREE.SphereGeometry(0.034, 12, 10), dark, elbow));
    g.add(strut(elbow, wrist, 0.023, body));
    g.add(mesh(new THREE.BoxGeometry(0.045, 0.055, 0.032), dark, [wrist[0], wrist[1] - 0.038, wrist[2]]));
  }

  // -- Neck post + bracket (0.83 - 0.88) ------------------------------------
  g.add(mesh(new THREE.CylinderGeometry(0.030, 0.036, 0.055, 10), body, [0, 0.855, 0]));
  g.add(mesh(new THREE.BoxGeometry(0.075, 0.026, 0.05), dark, [0, 0.888, 0.005]));

  // -- Kiosk screen (0.88 - 1.00), tilted for user interaction --------------
  // Dimmed relative to the accent material: a flat panel this large facing the
  // camera at full accent intensity blooms into a featureless white blob.
  const screenMat = accent.clone();
  screenMat.emissiveIntensity = 0.62;

  const screen = new THREE.Group();
  screen.add(mesh(new THREE.BoxGeometry(0.44, 0.32, 0.028), body));                       // bezel
  screen.add(mesh(new THREE.BoxGeometry(0.40, 0.28, 0.030), dark));                       // recess

  const panel = mesh(new THREE.PlaneGeometry(0.375, 0.255), screenMat, [0, 0, 0.017]);
  // Tagged so the voice module can tint it per interaction state — the robot's
  // own screen reacts while a visitor is talking to it.
  panel.userData.role = 'kairaScreen';
  screen.add(panel);
  screen.add(mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.008, 10), dark,              // camera
    [0, 0.138, 0.016], [Math.PI / 2, 0, 0]));
  screen.position.set(0, 0.952, 0.022);
  screen.rotation.x = -0.30;
  g.add(screen);

  return g;
}

// ---------------------------------------------------------------------------
// Bike-share lock — stylized bicycle for context, glowing U-lock as the product.
// ---------------------------------------------------------------------------
export function buildBikeLock(accentHex) {
  const { body, accent, tinted } = makeMaterials(accentHex);
  const g = new THREE.Group();

  const dark = new THREE.MeshStandardMaterial({
    color: 0x39424f, roughness: 0.7, metalness: 0.25, flatShading: true,
  });

  // Real diamond-frame joint coordinates. Front wheel is -x, rear is +x.
  const REAR = [ 0.52, 0.34, 0];
  const FRONT = [-0.52, 0.34, 0];
  const BB = [ 0.14, 0.20, 0];   // bottom bracket
  const SEAT = [ 0.40, 0.66, 0];   // top of seat tube
  const HEAD_T = [-0.34, 0.64, 0];   // top of head tube
  const HEAD_B = [-0.40, 0.50, 0];   // bottom of head tube

  // Wheels: tyre, rim and spokes
  for (const [cx, cy] of [FRONT, REAR]) {
    const w = new THREE.Group();
    w.add(mesh(new THREE.TorusGeometry(0.335, 0.032, 10, 36), dark));
    w.add(mesh(new THREE.TorusGeometry(0.295, 0.012, 8, 36), body));
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI;
      w.add(mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.59, 4), body, [0, 0, 0], [0, 0, a]));
    }
    w.add(mesh(new THREE.CylinderGeometry(0.026, 0.026, 0.055, 10), body, [0, 0, 0], [Math.PI / 2, 0, 0]));
    w.position.set(cx, cy, 0);
    g.add(w);
  }

  // Frame — every member spans two real joints, so the triangles actually close
  g.add(strut(HEAD_T, SEAT,   0.020, body));   // top tube
  g.add(strut(HEAD_B, BB,     0.021, body));   // down tube
  g.add(strut(BB,     SEAT,   0.019, body));   // seat tube
  g.add(strut(HEAD_T, HEAD_B, 0.024, body));   // head tube
  for (const dz of [-0.045, 0.045]) {
    g.add(strut([BB[0], BB[1], dz],     [REAR[0], REAR[1], dz],  0.013, body));  // chainstays
    g.add(strut([SEAT[0], SEAT[1], dz], [REAR[0], REAR[1], dz],  0.012, body));  // seatstays
    g.add(strut([HEAD_B[0], HEAD_B[1], dz], [FRONT[0], FRONT[1], dz], 0.014, body)); // fork legs
  }

  // Drivetrain — chainring and cranks read instantly as "bicycle"
  g.add(mesh(new THREE.CylinderGeometry(0.088, 0.088, 0.010, 20), dark, BB, [Math.PI / 2, 0, 0]));
  g.add(mesh(new THREE.CylinderGeometry(0.030, 0.030, 0.055, 10), body, BB, [Math.PI / 2, 0, 0]));
  g.add(strut([BB[0], BB[1], 0.05], [BB[0] - 0.03, BB[1] - 0.12, 0.05], 0.010, dark));
  g.add(strut([BB[0], BB[1], -0.05], [BB[0] + 0.03, BB[1] + 0.12, -0.05], 0.010, dark));

  // Saddle and bars
  g.add(strut(SEAT, [0.40, 0.74, 0], 0.014, body));
  g.add(mesh(new THREE.BoxGeometry(0.17, 0.028, 0.06), dark, [0.395, 0.755, 0]));
  g.add(strut(HEAD_T, [-0.32, 0.72, 0], 0.014, body));
  g.add(mesh(new THREE.CylinderGeometry(0.013, 0.013, 0.30, 10), dark, [-0.32, 0.725, 0], [Math.PI / 2, 0, 0]));

  // -- The U-lock. This is the actual product, so it carries the emissive
  // accent while the bicycle stays neutral.
  //
  // Sited in the open rear triangle rather than over the hub: centred on the
  // wheel its glow washed out against the spokes and read as a bright blob
  // instead of a recognisable lock. Only the shackle is fully emissive — a
  // solid glowing mass loses its outline under bloom.
  // Mid-strength emissive: at full accent the shackle's glow bled over its own
  // outline and the lock read as a green haze on the wheel. This keeps the U
  // shape legible while the tile still reads unmistakably green.
  const lockMat = accent.clone();
  lockMat.emissiveIntensity = 0.55;

  const lock = new THREE.Group();
  lock.add(mesh(new THREE.TorusGeometry(0.145, 0.030, 10, 22, Math.PI), lockMat, [0, 0.06, 0]));  // shackle
  lock.add(mesh(new THREE.BoxGeometry(0.325, 0.068, 0.068), lockMat, [0, 0.05, 0]));              // crossbar
  lock.add(mesh(new THREE.BoxGeometry(0.105, 0.092, 0.088), body, [0, 0.05, 0]));                 // barrel
  lock.add(mesh(new THREE.CylinderGeometry(0.020, 0.020, 0.095, 12), accent, [0, 0.05, 0], [Math.PI / 2, 0, 0])); // keyway
  // Pulled toward the viewer so it silhouettes against the dark background
  // instead of disappearing into the spokes behind it.
  lock.position.set(0.36, 0.40, 0.155);
  lock.rotation.z = -0.16;
  g.add(lock);

  return g;
}

// ---------------------------------------------------------------------------
// Trading platform — no physical form exists, so: a 3D candlestick chart.
// ---------------------------------------------------------------------------
export function buildTrading(accentHex) {
  const { body, accent, tinted } = makeMaterials(accentHex);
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

    // Candle bodies are tinted, not full accent: five accent-material blocks
    // clustered together overwhelm the bloom pass and render as one white
    // smear. The thin ribbon below carries the glow instead.
    g.add(mesh(new THREE.BoxGeometry(0.12, c.h, 0.12), c.up ? tinted : body, [x, mid, 0]));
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
