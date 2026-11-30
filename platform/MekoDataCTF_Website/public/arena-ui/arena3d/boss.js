import * as THREE from '../vendor/three/three.module.min.js';
import { buildBossShip } from './ships.js?v=boss2';
import { createBeacon } from './beacon.js?v=2';

const V = () => new THREE.Vector3();
const clamp = (n, a, b) => Math.max(a, Math.min(b, n));
const STRIKE_SECONDS = 1.25;
const BEAM_SECONDS = 1.62;

async function lightningTexture(file, tone) {
  const image = new Image();
  image.src = '/arena-ui/assets/' + file;
  await image.decode();
  const vertical = image.height > image.width;
  const canvas = document.createElement('canvas');
  canvas.width = vertical ? image.height : image.width;
  canvas.height = vertical ? image.width : image.height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  if (vertical) { ctx.translate(canvas.width, 0); ctx.rotate(Math.PI / 2); }
  ctx.drawImage(image, 0, 0);
  const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height);
  for (let i = 0; i < pixels.data.length; i += 4) {
    const r = pixels.data[i], g = pixels.data[i + 1], b = pixels.data[i + 2];
    const primary = tone === 'blue' ? g : r;
    const other = tone === 'blue' ? Math.max(r, b) : Math.max(g, b);
    const strength = tone === 'blue'
      ? clamp(Math.max((primary - other - 45) * 2.4, (Math.max(r, g, b) - 135) * 1.7) / 130, 0, 1)
      : clamp((r - 145) / 100, 0, 1);
    pixels.data[i] = tone === 'blue' ? 15 + strength * 45 : 255;
    pixels.data[i + 1] = tone === 'blue' ? 85 + strength * 85 : 20 + strength * 45;
    pixels.data[i + 2] = tone === 'blue' ? 255 : 35 + strength * 40;
    pixels.data[i + 3] = Math.round(strength * 255);
  }
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.putImageData(pixels, 0, 0);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

export async function createCheckerBoss(scene, camera, hud, section, glowTex, onImpact) {
  const [blueTex, redTex] = await Promise.all([
    lightningTexture('boss-green.jpeg', 'blue'),
    lightningTexture('boss-red.jpeg', 'red'),
  ]);
  const model = buildBossShip();
  const group = model.group;
  group.scale.setScalar(1.3 * 0.8);
  const pulseBeacon = createBeacon(group, glowTex, .57, 1.4);
  scene.add(group);
  const label = document.createElement('div');
  label.className = 'boss-plate';
  label.innerHTML = '<img src="/arena-ui/assets/boss-skull.avif" alt=""><b>BOSS</b>';
  hud.appendChild(label);

  const beamGeometry = new THREE.PlaneGeometry(1, 1);
  const beams = [], smoke = [];
  const pendingBatches = new Map();
  const start = V(), end = V(), axis = V(), normal = V(), side = V(), mid = V();
  const basis = new THREE.Matrix4();
  const patrol = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0, 2.5, -5), new THREE.Vector3(5.8, 1.5, 0),
    new THREE.Vector3(9, -1.1, -11), new THREE.Vector3(3, -2.1, -3),
    new THREE.Vector3(-6, -1, 0), new THREE.Vector3(-10, 2.7, -12),
    new THREE.Vector3(-3, 3.4, -13),
  ], true, 'catmullrom', .35);
  const tangent = V();
  let nextSmoke = 0;
  const smokeUntil = new Map();

  function strike(hits, t, batchId) {
    // One shared timestamp means every affected ship is struck on the same frame.
    pendingBatches.set(batchId, hits.length);
    for (const { team, delta } of hits) {
      const color = delta < 0 ? 0xff4056 : 0x39bfff;
      const material = new THREE.MeshBasicMaterial({ map: delta < 0 ? redTex : blueTex, color: 0xffffff,
        side: THREE.DoubleSide, transparent: true, opacity: 0, blending: THREE.AdditiveBlending,
        depthWrite: false, toneMapped: false });
      const mesh = new THREE.Mesh(beamGeometry, material);
      mesh.frustumCulled = false;
      scene.add(mesh);
      beams.push({ mesh, team, delta, color, t0: t, hit: false, batchId });
    }
    if (!hits.length) document.dispatchEvent(new CustomEvent('checker-impact', { detail: { id: batchId } }));
  }

  function puff(team) {
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0x87919f,
      transparent: true, opacity: .42, depthWrite: false }));
    sprite.position.copy(team.group.position).add(new THREE.Vector3(Math.random() * .8 - .4, .2, 0));
    sprite.scale.setScalar(.25);
    scene.add(sprite);
    smoke.push({ sprite, age: 0, drift: new THREE.Vector3(Math.random() * .3 - .15, .48 + Math.random() * .3, 0) });
  }

  function update(t, dt) {
    // A closed spline visits the near, far, left and right edges of the arena.
    const route = (t / 48) % 1;
    patrol.getPoint(route, group.position);
    patrol.getTangent(route, tangent);
    group.rotation.set(.22 * Math.sin(t * .23) + .1 * tangent.y, t * .38, .18 * Math.sin(t * .19));
    pulseBeacon(t);
    const p = group.position.clone().add(new THREE.Vector3(0, 1.1, 0)).project(camera);
    label.style.transform = `translate3d(${((p.x + 1) * section.clientWidth / 2).toFixed(1)}px,${((1 - p.y) * section.clientHeight / 2).toFixed(1)}px,0) translate(-50%,-100%)`;

    for (let i = beams.length - 1; i >= 0; i--) {
      const beam = beams[i], age = t - beam.t0, u = clamp(age / STRIKE_SECONDS, 0, 1);
      group.localToWorld(start.copy(model.muzzle));
      end.copy(beam.team.group.position).add(new THREE.Vector3(0, .2, 0));
      axis.copy(end).sub(start);
      const distance = axis.length();
      axis.normalize();
      mid.copy(start).addScaledVector(axis, distance * u * .5);
      normal.copy(camera.position).sub(mid);
      normal.addScaledVector(axis, -normal.dot(axis)).normalize();
      side.copy(normal).cross(axis).normalize();
      basis.makeBasis(axis, side, normal);
      beam.mesh.quaternion.setFromRotationMatrix(basis);
      beam.mesh.position.copy(mid);
      beam.mesh.scale.set(Math.max(.01, distance * u), (beam.delta < 0 ? .48 : .62) + Math.sin(t * 21) * .04, 1);
      beam.mesh.material.opacity = u < .08 ? u / .08 : clamp((BEAM_SECONDS - age) / .32, 0, .78);
      if (u >= 1 && !beam.hit) {
        beam.hit = true;
        onImpact(beam.team, beam.delta, t, beam.color, end.clone());
        if (beam.delta < 0) smokeUntil.set(beam.team, t + 6);
        const remaining = pendingBatches.get(beam.batchId) - 1;
        if (remaining === 0) {
          pendingBatches.delete(beam.batchId);
          document.dispatchEvent(new CustomEvent('checker-impact', { detail: { id: beam.batchId } }));
        } else pendingBatches.set(beam.batchId, remaining);
      }
      if (age >= BEAM_SECONDS) { scene.remove(beam.mesh); beam.mesh.material.dispose(); beams.splice(i, 1); }
    }
    if (t >= nextSmoke) {
      for (const [team, until] of smokeUntil) {
        if (t >= until) smokeUntil.delete(team);
        else puff(team);
      }
      nextSmoke = t + .11;
    }
    for (let i = smoke.length - 1; i >= 0; i--) {
      const particle = smoke[i]; particle.age += dt;
      particle.sprite.position.addScaledVector(particle.drift, dt);
      particle.sprite.scale.setScalar(.25 + particle.age * .72);
      particle.sprite.material.opacity = .4 * (1 - particle.age / 1.5);
      if (particle.age >= 1.5) { scene.remove(particle.sprite); particle.sprite.material.dispose(); smoke.splice(i, 1); }
    }
  }

  return { group, strike, update };
}
