/* Procedural starships for the 3D arena, modelled after the ten reference images.
 * Every ship faces +Z, is centred on the origin, ~2.6 units long, and reports its muzzle and engine nozzles
 * so the arena can attach exhaust, muzzle flashes and recoil. A .glb listed in models/manifest.json can
 * replace any of them (see loadModelShip). */
import * as THREE from '../vendor/three/three.module.min.js';
import { mergeGeometries } from '../vendor/three/addons/utils/BufferGeometryUtils.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ---------- shared textures ----------
let panelTex = null;
function panelTexture() {
  if (panelTex) return panelTex;
  const c = document.createElement('canvas');
  c.width = c.height = 2048;
  const g = c.getContext('2d');
  g.scale(4, 4);  // shared high-resolution plating, sampled with mipmaps on distant ships
  g.fillStyle = '#a7adb8'; g.fillRect(0, 0, 512, 512);
  // hull plating: random panels with seams and a little grime
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 140; i++) {
    const w = 24 + rnd() * 120, h = 16 + rnd() * 70, x = rnd() * 512, y = rnd() * 512;
    const v = 150 + rnd() * 50 | 0;
    g.fillStyle = `rgb(${v},${v + 3},${v + 10})`; g.fillRect(x, y, w, h);
    g.strokeStyle = 'rgba(40,44,56,.55)'; g.lineWidth = 1.2; g.strokeRect(x + .5, y + .5, w, h);
  }
  for (let i = 0; i < 260; i++) { g.fillStyle = `rgba(30,34,46,${rnd() * .5})`; g.fillRect(rnd() * 512, rnd() * 512, 2, 2); }
  panelTex = new THREE.CanvasTexture(c);
  panelTex.wrapS = panelTex.wrapT = THREE.RepeatWrapping;
  panelTex.colorSpace = THREE.SRGBColorSpace;
  panelTex.anisotropy = 4;
  return panelTex;
}

function materials(accent, opts = {}) {
  const hull = new THREE.MeshStandardMaterial({ color: opts.hull ?? 0xc3c8d2, map: panelTexture(), metalness: 0.82,
    roughness: opts.rough ?? 0.34, envMapIntensity: opts.env ?? 1.0 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x262c3a, metalness: 0.75, roughness: 0.42, envMapIntensity: 1 });
  const trim = new THREE.MeshStandardMaterial({ color: opts.trim ?? 0x2a3550, metalness: 0.6, roughness: 0.35, envMapIntensity: 1 });
  const glass = new THREE.MeshPhysicalMaterial({ color: opts.glass ?? 0x1d6fb8, metalness: 0.2, roughness: 0.04, clearcoat: 1,
    clearcoatRoughness: 0.12, envMapIntensity: 1.0, emissive: new THREE.Color(opts.glass ?? 0x1d6fb8).multiplyScalar(0.35) });
  // neon is pushed well above 1.0 so the bloom pass picks it up
  const neon = new THREE.MeshBasicMaterial({ color: new THREE.Color(accent).multiplyScalar(1.7), toneMapped: false });
  const hot = new THREE.MeshBasicMaterial({ color: new THREE.Color(accent).lerp(new THREE.Color(0xffffff), 0.55).multiplyScalar(1.5), toneMapped: false });
  return { hull, dark, trim, glass, neon, hot };
}

// ---------- geometry helpers ----------
/** Flat plate from (x, z) outline points, `t` thick, lying in the XZ plane. */
function plate(points, t, mat, bevel = 0.015) {
  const shape = new THREE.Shape(points.map(([x, z]) => new THREE.Vector2(x, -z)));
  const geo = new THREE.ExtrudeGeometry(shape, { depth: t, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 2 });
  geo.rotateX(-Math.PI / 2);
  geo.translate(0, -t / 2, 0);
  geo.computeVertexNormals();
  return new THREE.Mesh(geo, mat);
}
const mirrorX = pts => pts.map(([x, z]) => [-x, z]).reverse();
/** Vertical fin from (z, y) outline points. */
function fin(points, t, mat) {
  const shape = new THREE.Shape(points.map(([z, y]) => new THREE.Vector2(z, y)));
  const geo = new THREE.ExtrudeGeometry(shape, { depth: t, bevelEnabled: true, bevelThickness: 0.01, bevelSize: 0.01, bevelSegments: 1 });
  geo.rotateY(-Math.PI / 2);
  geo.translate(t / 2, 0, 0);
  return new THREE.Mesh(geo, mat);
}
/** Glowing bar between two points. */
function strip(a, b, w, mat) {
  const len = a.distanceTo(b);
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, w * 0.55, len), mat);
  m.position.copy(a).add(b).multiplyScalar(0.5);
  m.lookAt(b);
  return m;
}
/** Cylinder whose axis runs along Z. */
function tube(r1, r2, len, mat, seg = 18) {
  const geo = new THREE.CylinderGeometry(r1, r2, len, seg);
  geo.rotateX(Math.PI / 2);   // +Y axis -> +Z
  return new THREE.Mesh(geo, mat);
}
function ring(r, t, mat) {
  return new THREE.Mesh(new THREE.TorusGeometry(r, t, 10, 40), mat);
}
function nozzle(group, m, pos, r, engines) {
  const rim = ring(r, r * 0.16, m.neon); rim.position.copy(pos); group.add(rim);
  const core = new THREE.Mesh(new THREE.CircleGeometry(r * 0.82, 28), m.hot);
  core.position.copy(pos).add(V(0, 0, -0.005)); core.rotation.y = Math.PI; group.add(core);
  engines.push({ pos: pos.clone().add(V(0, 0, -0.02)), radius: r });
}
const add = (g, mesh, x = 0, y = 0, z = 0) => { mesh.position.set(x, y, z); g.add(mesh); return mesh; };

// ---------- RAPTOR: sharp delta fighter, blue neon (reference 2) ----------
function raptor(accent) {
  const m = materials(accent, { hull: 0xc9ced8, trim: 0x2b3448, glass: 0x2a9cff });
  const g = new THREE.Group(), engines = [];
  const body = tube(0.3, 0.36, 1.35, m.hull, 6); body.scale.set(1, 0.58, 1); add(g, body, 0, 0, -0.25);
  const noseGeo = new THREE.ConeGeometry(0.3, 1.55, 6); noseGeo.rotateX(Math.PI / 2);
  const nose = new THREE.Mesh(noseGeo, m.hull); nose.scale.set(1, 0.58, 1); add(g, nose, 0, 0, 1.2);
  const tailGeo = new THREE.ConeGeometry(0.36, 0.45, 6); tailGeo.rotateX(-Math.PI / 2);
  const tail = new THREE.Mesh(tailGeo, m.dark); tail.scale.set(1, 0.58, 1); add(g, tail, 0, 0, -1.15);
  const canopy = new THREE.Mesh(new THREE.SphereGeometry(0.2, 20, 14), m.glass); canopy.scale.set(0.85, 0.62, 2.3); add(g, canopy, 0, 0.15, 0.5);
  const wing = [[0.22, 0.55], [1.55, -0.5], [1.64, -0.82], [0.28, -1.0]];
  add(g, plate(wing, 0.05, m.hull)); add(g, plate(mirrorX(wing), 0.05, m.hull));
  const canard = [[0.2, 1.02], [0.62, 0.74], [0.64, 0.62], [0.22, 0.72]];
  add(g, plate(canard, 0.03, m.trim)); add(g, plate(mirrorX(canard), 0.03, m.trim));
  for (const s of [-1, 1]) {
    const pod = tube(0.05, 0.06, 0.6, m.dark, 10); add(g, pod, s * 1.6, 0, -0.62);
    const ant = tube(0.008, 0.008, 0.62, m.dark, 5); add(g, ant, s * 1.6, 0.03, -0.02);
    add(g, strip(V(s * 1.6, 0.03, 0.29), V(s * 1.6, 0.03, 0.33), 0.03, m.hot));
    const nac = tube(0.15, 0.17, 0.95, m.hull, 16); add(g, nac, s * 0.42, 0.13, -0.72);
    const intake = ring(0.14, 0.025, m.neon); add(g, intake, s * 0.42, 0.13, -0.24);
    nozzle(g, m, V(s * 0.42, 0.13, -1.2), 0.13, engines);
    const f = fin([[-0.45, 0], [-1.08, 0], [-1.2, 0.62], [-1.0, 0.62]], 0.035, m.trim); f.position.set(s * 0.26, 0.12, 0); f.rotation.z = -s * 0.22; g.add(f);
    add(g, strip(V(s * 0.27, 0.13, -0.47), V(s * 0.39, 0.72, -1.0), 0.022, m.neon));
    // neon edge lines along the leading edge and fuselage
    add(g, strip(V(s * 0.25, 0.035, 0.5), V(s * 1.52, 0.035, -0.46), 0.024, m.neon));
    add(g, strip(V(s * 0.3, 0.03, -0.98), V(s * 1.6, 0.03, -0.8), 0.018, m.neon));
    add(g, strip(V(s * 0.26, 0.02, 1.0), V(s * 0.3, 0.02, -0.9), 0.02, m.neon));
  }
  return { group: g, mats: m, engines, muzzle: V(0, 0, 1.98), size: V(3.3, 0.9, 3.0) };
}

// ---------- EMBER: armoured saucer, orange engines, maroon trim (reference 3) ----------
function saucer(accent) {
  const m = materials(accent, { hull: 0xb9bcc4, trim: 0x6a1f24, glass: 0x2b3a55, rough: 0.38 });
  const g = new THREE.Group(), engines = [];
  const profile = [[0, 0.17], [0.55, 0.16], [0.98, 0.11], [1.2, 0.04], [1.26, -0.01], [1.18, -0.07], [0.8, -0.11], [0, -0.12]].map(([r, y]) => new THREE.Vector2(r, y));
  const disc = new THREE.Mesh(new THREE.LatheGeometry(profile, 56), m.hull); add(g, disc, 0, 0, 0.42);
  const band = ring(1.235, 0.05, m.trim); band.rotation.x = Math.PI / 2; add(g, band, 0, 0.0, 0.42);
  const lamp = ring(1.27, 0.012, m.neon); lamp.rotation.x = Math.PI / 2; add(g, lamp, 0, -0.035, 0.42);
  const dome = new THREE.Mesh(new THREE.SphereGeometry(0.34, 28, 16, 0, Math.PI * 2, 0, Math.PI / 2), m.glass);
  dome.scale.set(1, 0.6, 1.3); add(g, dome, 0, 0.14, 0.18);
  const spine = tube(0.46, 0.58, 1.25, m.hull, 12); spine.scale.set(1, 0.42, 1); add(g, spine, 0, 0.02, -0.55);
  const deck = plate([[0.55, -0.05], [0.7, -1.05], [-0.7, -1.05], [-0.55, -0.05]], 0.07, m.trim); add(g, deck, 0, 0.13, 0);
  const pods = [[-0.64, -0.03, -0.95, 0.19], [0.64, -0.03, -0.95, 0.19], [0, 0.33, -0.85, 0.15]];
  for (const [x, y, z, r] of pods) {
    add(g, tube(r * 0.9, r, 1.15, m.hull, 18), x, y, z);
    const b = ring(r * 1.02, 0.03, m.trim); add(g, b, x, y, z + 0.25);
    const b2 = ring(r * 1.02, 0.03, m.trim); add(g, b2, x, y, z - 0.3);
    nozzle(g, m, V(x, y, z - 0.58), r * 0.86, engines);
  }
  // running lights / windows along the rim
  for (let i = -6; i <= 6; i++) {
    const a = i * 0.13, r = 1.02;
    add(g, new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 8), m.hot), Math.sin(a) * r, 0.085, 0.42 + Math.cos(a) * r);
  }
  add(g, strip(V(-0.45, 0.17, -0.2), V(-0.58, 0.17, -1.0), 0.02, m.neon));
  add(g, strip(V(0.45, 0.17, -0.2), V(0.58, 0.17, -1.0), 0.02, m.neon));
  return { group: g, mats: m, engines, muzzle: V(0, 0, 1.72), size: V(2.6, 0.8, 3.0) };
}

// ---------- MANTA: smooth flying-wing drone, twin ring engines (reference 4) ----------
function manta(accent) {
  // a mirror-smooth shell reflects the bright warp core and blooms into a blocky halo, so keep it satin
  const m = materials(accent, { hull: 0xd0d4dc, trim: 0x1c2238, glass: 0x2448c8, rough: 0.4, env: 0.7 });
  m.hull.map = null; m.hull.needsUpdate = true;   // glossy, seamless shell like the reference
  const g = new THREE.Group(), engines = [];
  const body = new THREE.Mesh(new THREE.SphereGeometry(0.5, 40, 28), m.hull); body.scale.set(0.78, 0.5, 2.05); add(g, body, 0, 0.05, 0.08);
  const wing = [[0.28, 0.45], [1.62, -0.55], [1.56, -0.86], [0.32, -0.92]];
  const wl = plate(wing, 0.07, m.hull, 0.04); wl.rotation.z = 0.06; g.add(wl);
  const wr = plate(mirrorX(wing), 0.07, m.hull, 0.04); wr.rotation.z = -0.06; g.add(wr);
  for (const s of [-1, 1]) {
    add(g, strip(V(s * 0.3, 0.05, 0.42), V(s * 1.58, 0.11, -0.53), 0.022, m.neon));
    const pod = tube(0.19, 0.21, 0.6, m.hull, 24); add(g, pod, s * 0.32, -0.02, -0.78);
    const r1 = ring(0.2, 0.035, m.trim); add(g, r1, s * 0.32, -0.02, -1.04);
    nozzle(g, m, V(s * 0.32, -0.02, -1.1), 0.16, engines);
    const dorsal = fin([[-0.4, 0], [-0.8, 0], [-0.72, 0.28], [-0.55, 0.28]], 0.03, m.trim); dorsal.position.set(s * 0.28, 0.16, 0); dorsal.rotation.z = -s * 0.35; g.add(dorsal);
    const curve = new THREE.CatmullRomCurve3([V(s * 0.3, 0.16, 0.75), V(s * 0.39, 0.15, 0.1), V(s * 0.35, 0.12, -0.55)]);
    g.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 24, 0.018, 6), m.neon));
    for (let i = 0; i < 5; i++) add(g, new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.07, 0.012), m.neon), s * 0.39, 0.06, 0.28 - i * 0.05);
  }
  const keel = fin([[-0.25, 0], [-0.78, 0], [-0.68, -0.62], [-0.52, -0.62]], 0.03, m.trim); keel.position.y = -0.14; g.add(keel);
  const sensor = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.14, 0.1), m.dark); add(g, sensor, 0, -0.02, -1.02);
  const lens = new THREE.Mesh(new THREE.CircleGeometry(0.04, 16), m.glass); lens.rotation.y = Math.PI; add(g, lens, 0, -0.02, -1.075);
  const cockpit = new THREE.Mesh(new THREE.SphereGeometry(0.2, 24, 16), m.glass); cockpit.scale.set(0.9, 0.45, 1.6); add(g, cockpit, 0, 0.24, 0.45);
  return { group: g, mats: m, engines, muzzle: V(0, 0.05, 1.12), size: V(3.3, 0.8, 2.3) };
}

// Seven additional hulls use real meshes. Their silhouettes follow the supplied
// azimuth references; every moving part remains in the same +Z coordinate frame.
function customHull(key, accent) {
  const base = { a: raptor, b: manta, c: saucer, d: raptor,
    e: saucer, f: raptor, janson: saucer }[key](accent);
  const { group: g, mats: m, engines } = base;
  const box = (x, y, z, sx, sy, sz, mat = m.hull) =>
    add(g, new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), mat), x, y, z);
  const globe = (x, y, z, sx, sy, sz, mat = m.glass) => {
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), mat);
    mesh.scale.set(sx, sy, sz);
    return add(g, mesh, x, y, z);
  };
  const pod = (x, y, z, radius, length, mat = m.hull) =>
    add(g, tube(radius, radius * 1.08, length, mat, 20), x, y, z);
  if (key === 'a') {
    m.hull.color.setHex(0x515764); m.trim.color.setHex(0x252b34);
    box(0, .1, -.15, 1.25, .52, 2.15);
    for (const s of [-1, 1]) {
      box(s * .88, -.03, -.25, .5, .32, 2.35);
      box(s * .88, .15, -.22, .48, .16, 1.5, m.trim);
      for (let i = 0; i < 5; i++) box(s * 1.15, .12, -.95 + i * .45, .06, .12, .15, m.neon);
      nozzle(g, m, V(s * .92, -.08, -1.5), .18, engines);
    }
    base.size.set(3.25, .9, 3.2);
  } else if (key === 'b') {
    m.hull.color.setHex(0xd7d9d9); m.hull.map = null; m.hull.roughness = .19; m.hull.needsUpdate = true;
    globe(0, .12, .1, .47, .6, 1.04, m.hull);
    for (const s of [-1, 1]) {
      const curve = new THREE.CatmullRomCurve3([
        V(s * .28, .08, 1.1), V(s * .72, .7, .4), V(s * .8, .82, -.4), V(s * .47, .3, -1.1)]);
      g.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 24, .075, 9), m.hull));
      const hoop = ring(.6, .06, m.trim); hoop.rotation.x = Math.PI / 2;
      add(g, hoop, s * .7, .04, -.34);
    }
    base.size.set(3.3, 1.8, 2.7);
  } else if (key === 'c') {
    m.hull.color.setHex(0x777a7e); m.glass.color.setHex(0x8c2026);
    const rim = ring(.62, .095, m.trim); add(g, rim, 0, .07, 1.46);
    globe(0, .07, 1.44, .5, .5, .12);
    for (const s of [-1, 1]) {
      pod(s * .82, .02, -.55, .25, 1.28);
      nozzle(g, m, V(s * .82, .02, -1.22), .21, engines);
      add(g, plate([[s * .55, .5], [s * 1.55, .15], [s * 1.6, -.32], [s * .5, -.4]], .05, m.hull));
    }
    base.size.set(3.25, 1.1, 3);
  } else if (key === 'd') {
    m.hull.color.setHex(0xc4c6c8); m.trim.color.setHex(0x747775);
    box(0, -.08, -.25, 1.25, .55, 2.5);
    for (const s of [-1, 1]) {
      box(s * .95, .15, -.25, .68, .18, 2.2, m.trim);
      pod(s * 1.25, -.02, -.75, .27, 1.55);
      nozzle(g, m, V(s * 1.25, -.02, -1.52), .24, engines);
      for (let i = 0; i < 4; i++) add(g, strip(V(s * .55, .3, -.95 + i * .5),
        V(s * 1.22, .3, -.48 + i * .5), .027, m.hull));
    }
    base.size.set(3.7, .9, 3.3);
  } else if (key === 'e') {
    m.hull.color.setHex(0x8795a9); m.trim.color.setHex(0x3c4659);
    for (const s of [-1, 1]) {
      const wing = fin([[-1.25, -.85], [1.05, -.85], [1.05, .88], [-1.25, .88]], .12, m.hull);
      wing.position.x = s * 1.45; g.add(wing);
      for (const y of [-.57, .57]) box(s * 1.45, y, -.1, .1, .035, 1.9, m.trim);
      pod(s * .82, 0, -.63, .2, 1.2);
      nozzle(g, m, V(s * .82, 0, -1.25), .18, engines);
    }
    const rim = ring(.45, .07, m.trim); add(g, rim, 0, .08, 1.45);
    globe(0, .08, 1.46, .36, .36, .1, m.glass);
    base.size.set(3.45, 1.8, 3.1);
  } else if (key === 'f') {
    m.hull.color.setHex(0xd0d0d2); m.trim.color.setHex(0x9a2838);
    for (const s of [-1, 1]) {
      const prong = plate([[s * .42, 1.25], [s * 1.18, 1.48], [s * 1.3, -1],
        [s * .67, -.95]], .08, m.hull, .035);
      prong.rotation.z = s * .11; g.add(prong);
      add(g, strip(V(s * .79, .09, 1.1), V(s * 1.23, .09, -.82), .055, m.trim));
      pod(s * .65, -.02, -.82, .2, .85);
      nozzle(g, m, V(s * .65, -.02, -1.26), .17, engines);
    }
    globe(0, .28, .48, .33, .24, .68, m.dark);
    base.size.set(3.2, 1, 3.35);
  } else if (key === 'janson') {
    // Team 10 shares a saucer base with Team 02; a clean white ceramic hull and
    // silver trim make its silhouette readable as a separate craft in combat.
    m.hull.color.setHex(0xf7f9ff); m.hull.map = null; m.hull.metalness = .55;
    m.hull.roughness = .3; m.hull.needsUpdate = true;
    m.trim.color.setHex(0xaebbd0);
    m.dark.color.setHex(0x7789a5);
    m.glass.color.setHex(0xb9e9ff);
    const saucerDeck = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.04, .13, 48), m.hull);
    add(g, saucerDeck, 0, .1, .65);
    const rail = ring(1.16, .026, m.trim); rail.rotation.x = Math.PI / 2; add(g, rail, 0, .18, .65);
    for (const s of [-1, 1]) {
      pod(s * 1.22, .13, -.64, .21, 1.9);
      add(g, strip(V(s * .56, .1, -.15), V(s * 1.2, .13, -.88), .08, m.hull));
      nozzle(g, m, V(s * 1.22, .13, -1.6), .19, engines);
      for (let i = 0; i < 4; i++) box(s * .46, .22, -.6 + i * .33, .065, .02, .12, m.neon);
    }
    base.size.set(3, .9, 3.45);
  }
  return base;
}

const BUILDERS = { raptor, saucer, manta,
  a: accent => customHull('a', accent), b: accent => customHull('b', accent),
  c: accent => customHull('c', accent), d: accent => customHull('d', accent),
  e: accent => customHull('e', accent), f: accent => customHull('f', accent),
  janson: accent => customHull('janson', accent) };

/** Merge every part that shares a material into one mesh: ~60 parts become ~6 draw calls per ship. */
function bake(group) {
  const byMat = new Map();
  for (const child of [...group.children]) {
    if (!child.isMesh) continue;
    child.updateMatrix();
    let geo = child.geometry.clone().applyMatrix4(child.matrix);
    if (geo.index) geo = geo.toNonIndexed();
    for (const name of Object.keys(geo.attributes)) if (!['position', 'normal', 'uv'].includes(name)) geo.deleteAttribute(name);
    if (!geo.attributes.uv) geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(geo.attributes.position.count * 2), 2));
    if (!byMat.has(child.material)) byMat.set(child.material, []);
    byMat.get(child.material).push(geo);
    group.remove(child);
  }
  for (const [material, geos] of byMat) group.add(new THREE.Mesh(mergeGeometries(geos, false), material));
}

// Checker boss: a circular command saucer with a lit dome and a dense underside emitter.
// Its 3.3-unit diameter matches the fighters before the arena applies the 0.8 scale.
export function buildBossShip() {
  const m = materials(0x159de5, { hull: 0x354052, trim: 0x142031, glass: 0x243144, rough: 0.46, env: 0.3 });
  m.hull.map = null;
  m.hull.metalness = 0.62;
  m.hull.needsUpdate = true;  // smooth metal shell; no panel/checker texture
  m.glass.emissive.setHex(0x061522);
  m.glass.metalness = 0.38;
  m.glass.roughness = 0.2;
  m.neon.color.setHex(0x1295e7);
  m.hot.color.setHex(0x22a8f2);
  const g = new THREE.Group();
  const profile = [[0, .17], [.45, .17], [.72, .15], [1.08, .11], [1.42, .06], [1.62, .015],
    [1.67, -.025], [1.62, -.07], [1.4, -.12], [1.07, -.19], [.78, -.31], [.5, -.4], [0, -.42]]
    .reverse().map(([r, y]) => new THREE.Vector2(r, y));
  add(g, new THREE.Mesh(new THREE.LatheGeometry(profile, 128), m.hull));
  for (const [r, y, width, mat] of [[1.62, -.045, .028, m.trim], [1.59, -.055, .012, m.neon],
    [.64, .185, .04, m.trim], [.61, .215, .018, m.neon], [.78, -.31, .017, m.trim], [.48, -.42, .025, m.neon]]) {
    const band = new THREE.Mesh(new THREE.TorusGeometry(r, width, 12, 128), mat);
    band.rotation.x = Math.PI / 2;
    add(g, band, 0, y);
  }
  const dome = new THREE.Mesh(new THREE.SphereGeometry(.61, 64, 32, 0, Math.PI * 2, 0, Math.PI / 2), m.glass);
  dome.scale.y = .62; add(g, dome, 0, .17);
  const core = new THREE.Mesh(new THREE.SphereGeometry(.43, 48, 24), m.hot);
  core.scale.y = .16; add(g, core, 0, -.43);
  for (let i = 0; i < 32; i++) {
    const a = i * Math.PI * 2 / 32;
    add(g, new THREE.Mesh(new THREE.SphereGeometry(.036, 12, 8), m.hot), Math.cos(a) * 1.56, -.07, Math.sin(a) * 1.56);
  }
  for (const [radius, y, count] of [[.68, -.34, 20], [.9, -.25, 28], [1.12, -.18, 36]]) {
    for (let i = 0; i < count; i++) {
      const a = i * Math.PI * 2 / count;
      add(g, new THREE.Mesh(new THREE.SphereGeometry(.018, 8, 6), m.neon), Math.cos(a) * radius, y, Math.sin(a) * radius);
    }
  }
  bake(g);
  return { group: g, mats: m, engines: [], muzzle: V(0, -.44, 0), size: V(3.34, .98, 3.34) };
}

export function buildShip(key, accent) {
  const ship = BUILDERS[key](accent);
  bake(ship.group);
  ship.key = key;
  return ship;
}

/** A cheap copy for the distant fleet: shares geometry and materials with the hero ship. */
export function cloneShip(ship) {
  return ship.group.clone(true);
}

/** Replace a procedural ship by a glTF model: normalised to the same length, centred, nose on +Z. */
export async function loadModelShip(GLTFLoader, url, fallback) {
  const gltf = await new GLTFLoader().loadAsync(url);
  const root = gltf.scene;
  const box = new THREE.Box3().setFromObject(root);
  const size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3());
  const k = fallback.size.z / Math.max(size.z, 1e-3);
  root.position.sub(centre.multiplyScalar(k));
  root.scale.setScalar(k);
  const g = new THREE.Group();
  g.add(root);
  root.traverse(o => { if (o.isMesh && o.material) o.material.envMapIntensity = 1.3; });
  return { ...fallback, group: g, mats: fallback.mats, size: size.multiplyScalar(k) };
}
