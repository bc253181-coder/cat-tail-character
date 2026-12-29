import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createAnimator, ACTIONS, WALK } from './anim.js';
import { buildMaterial } from './materials.js';
import { createShaper, defaults, KEYS, PARAMS, HANDLES, PRESETS } from './shape.js';

const $ = id => document.getElementById(id), canvas = $('view'), dock = $('dock');
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const state = { act: 'idle', speed: 1, tail: 1, bones: false, wire: false, spin: false, pause: calm, tab: 'body', pins: true };
const shape = defaults(), look = { hair: 0, skin: 0, eye: 0 };
const MODEL_BYTES = 21550975;

// ---------- 场景 ----------
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(24, 1, 0.1, 40);
{ const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.035).texture; scene.environmentIntensity = 0.72; pm.dispose(); }
const key = new THREE.DirectionalLight(0xfff1e6, 2.05); key.position.set(-1.7, 3.9, 3.4); key.target.position.set(0, 0.85, 0);
key.castShadow = true; Object.assign(key.shadow.camera, { left: -1.15, right: 1.15, top: 1.25, bottom: -1.25, near: 1, far: 9 });
key.shadow.mapSize.setScalar(2048); key.shadow.bias = -0.0005; key.shadow.normalBias = 0.010; key.shadow.radius = 4; key.shadow.intensity = 0.72;
const fill = new THREE.DirectionalLight(0xe9eeff, 0.75); fill.position.set(3, 1.6, 2.4);
const rim = new THREE.DirectionalLight(0xfff6ee, 1.7); rim.position.set(1.6, 2.8, -3.2);
scene.add(key, key.target, fill, rim);

const GROUND = -0.0032;
const shade = new THREE.Mesh(new THREE.CircleGeometry(4, 64), new THREE.ShadowMaterial({ color: 0x2a1c16, opacity: 0.30 }));
shade.rotation.x = -Math.PI / 2; shade.position.y = GROUND; shade.receiveShadow = true; scene.add(shade);
// 地面定位标记：走路时按步幅向后移动，用来看脚有没有打滑
const marks = new THREE.Mesh(new THREE.CircleGeometry(2.4, 64), new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, uniforms: { off: { value: 0 } },
  vertexShader: 'varying vec2 p;void main(){p=vec2(position.x,-position.y);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `varying vec2 p;uniform float off;void main(){vec2 q=vec2(p.x+.22,p.y+off);vec2 c=abs(fract(q/.62)-.5)*.62;vec2 w=fwidth(p)*.7+.0012;
    float a=(1.-smoothstep(w.x,w.x*2.,c.x))*(1.-step(.026,c.y))+(1.-smoothstep(w.y,w.y*2.,c.y))*(1.-step(.026,c.x));gl_FragColor=vec4(.36,.29,.25,min(a,1.)*.34*(1.-smoothstep(.8,2.2,length(p))));}`,
})); marks.rotation.x = -Math.PI / 2; marks.position.y = GROUND + 0.0004; scene.add(marks);
// 脚下的接触阴影
const blobs = ['l', 'r'].map(() => { const m = new THREE.Mesh(new THREE.PlaneGeometry(0.24, 0.42), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { k: { value: 1 } },
  vertexShader: 'varying vec2 u;void main(){u=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec2 u;uniform float k;void main(){float d=length(u);gl_FragColor=vec4(.10,.06,.05,k*.55*pow(max(0.,1.-d),1.6));}' }));
  m.rotation.x = -Math.PI / 2; m.position.y = GROUND + 0.0008; scene.add(m); return m; });

const controls = new OrbitControls(camera, canvas);
Object.assign(controls, { enableDamping: !calm, dampingFactor: 0.08, enablePan: false, minDistance: 0.45, maxDistance: 16, minPolarAngle: 0.35, maxPolarAngle: Math.PI * 0.505, rotateSpeed: 0.9, autoRotateSpeed: 2.2 });

// ---------- 取景 ----------
const VIEWS = { front: [0, 0.03], side: [-90, 0.03], back: [180, 0.03], quarter: [-28, 0.06], face: [-10, 0.02], feat: [0, 0.0], hair: [-24, 0.05] };
let tween = null, view = 'front';
const seen = e => { const q = e.getBoundingClientRect(); return q.width ? q : null; };
function insets() {                                            // 面板、控制条、标题占掉的边
  const W = innerWidth, H = innerHeight, p = seen($('panel')), d = seen(dock), m = seen($('mode')); let right = 0, bottom = 0;
  for (const q of [p, d, m]) { if (!q) continue; if (q.height > H * 0.7 && q.width < W * 0.6) right = Math.max(right, W - q.left); else if (q.top > H * 0.3 && !(q === m && right)) bottom = Math.max(bottom, H - q.top); }
  return { right, bottom, top: W <= 900 && H > 520 ? document.querySelector('header').offsetHeight + 12 : 0 };
}
function framing(name) {                                       // 按可用画面算距离，让人物避开标题、面板和底部控制条
  const i = insets(), h = innerHeight, w = innerWidth, freeH = Math.max(0.3, (h - i.bottom - i.top - 40) / h), freeW = Math.max(0.3, (w - i.right - 24) / w), t = Math.tan(camera.fov * Math.PI / 360);
  const eye = anim ? anim.joint[anim.id.eye_l].z : 1.672, top = eye + 0.145, hip = anim ? anim.joint[anim.id.pelvis].z : 1.074;
  const [tall, wide, y] = name === 'face' ? [0.36, 0.30, eye - 0.022] : name === 'feat' ? [0.235, 0.21, eye - 0.026] : name === 'hair' ? [top - hip + 0.16, 0.62, (top + hip) / 2] : [top + 0.13, 1.0, top / 2 - 0.005];
  const d = Math.max(tall / 2 / (t * freeH), wide / 2 / (t * w / h * freeW)), [az, el] = VIEWS[name], a = az * Math.PI / 180, target = new THREE.Vector3(0, y, 0);
  return { target, pos: new THREE.Vector3(Math.sin(a) * Math.cos(el), Math.sin(el), Math.cos(a) * Math.cos(el)).multiplyScalar(d).add(target) };
}
function go(name, instant) {
  view = name; document.body.classList.toggle('near', name === 'face' || name === 'feat'); const f = framing(name);
  if (instant || calm) { camera.position.copy(f.pos); controls.target.copy(f.target); tween = null; controls.update(); return; }
  const s0 = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target)), s1 = new THREE.Spherical().setFromVector3(f.pos.clone().sub(f.target));
  let dt = s1.theta - s0.theta; dt -= Math.round(dt / (2 * Math.PI)) * 2 * Math.PI; tween = { t: 0, s0, s1, dt, t0: controls.target.clone(), t1: f.target };
}
let edge = { right: 0, bottom: 0, top: 0 };
function resize() {
  const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); camera.aspect = w / h;
  const i = edge = insets(); camera.setViewOffset(w, h, Math.round(i.right / 2), Math.round((i.bottom - i.top) / 2), w, h); camera.updateProjectionMatrix();
}
addEventListener('resize', () => { resize(); if (!moved && view) go(view, true); });
let moved = false; const free = () => { moved = true; tween = null; view = ''; sync(); };
controls.addEventListener('start', free); canvas.addEventListener('wheel', free, { passive: true });

// ---------- 载入 ----------
async function fetchBytes(url, total) {
  const r = await fetch(url); if (!r.ok) throw new Error(url + ' ' + r.status);
  const rd = r.body.getReader(), parts = []; let n = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length;
    $('bar').firstChild.style.width = Math.min(100, n / total * 100) + '%'; $('msg').textContent = `正在载入模型 ${(n / 1048576).toFixed(1)} / ${(total / 1048576).toFixed(1)} MB`; }
  const out = new Uint8Array(n); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out.buffer;
}
const clay = new THREE.MeshStandardMaterial({ color: 0xd9d4d0, roughness: 0.8, polygonOffset: true, polygonOffsetFactor: 1.5, polygonOffsetUnits: 1.5, side: THREE.DoubleSide });   // 线框模式：素模 + 网格线
const inkLine = new THREE.MeshBasicMaterial({ color: 0x1d1715, wireframe: true, transparent: true, opacity: 0.16 }), wires = [];
function unpack(buf) {                                         // model.json 是分段 base64 的标准 GLB
  const parts = JSON.parse(new TextDecoder().decode(buf)).map(t => Uint8Array.from(atob(t), c => c.charCodeAt(0)));
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0)); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out.buffer;
}
let anim, bones, meshes = [], boneLines, bonePairs, triangles = 0;
async function load() {
  const [rig, buf] = await Promise.all([fetch('rig.json').then(r => r.json()), fetchBytes('model.json', MODEL_BYTES)]);
  $('msg').textContent = '正在搭建骨骼';
  const gltf = await new GLTFLoader().parseAsync(unpack(buf), ''), root = gltf.scene, cache = {};
  root.traverse(o => {
    if (!o.isSkinnedMesh) return; const n = o.material.name; meshes.push(o); triangles += o.geometry.index.count / 3;
    o.material = cache[n] ??= buildMaterial(n, o.material.color.clone()); o.material.name = n; o.frustumCulled = false;
    o.castShadow = !['cornea', 'lash', 'brow', 'caruncle', 'eyes', 'stocking', 'cap'].includes(n); o.receiveShadow = !['cornea', 'lash'].includes(n);
    o.userData.look = o.material; if (!['cornea', 'lash', 'brow', 'hair', 'tail', 'cap', 'caruncle'].includes(n)) wires.push(o);
    if (n === 'stocking') o.renderOrder = 1; if (n === 'cornea') o.renderOrder = 2;
  });
  for (const o of wires.splice(0)) { const w = new THREE.SkinnedMesh(o.geometry, inkLine); w.bind(o.skeleton, o.bindMatrix); w.frustumCulled = false; w.visible = false; o.parent.add(w); wires.push(w); }
  makeShapeable(rig); scene.add(root); bones = rig.names.map(n => root.getObjectByName(n)); anim = createAnimator(THREE, rig); applyShape(false); buildPins();
  // 骨骼显示：只画身体和尾巴的主骨架
  bonePairs = rig.names.map((n, i) => [rig.parent[i], i]).filter(([p, i]) => p >= 0 && !/^(skirt|hair|eye|lid)/.test(rig.names[i]));
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bonePairs.length * 6), 3));
  boneLines = new THREE.Group(); const mat = { color: 0x0a63ff, depthTest: false, transparent: true };
  boneLines.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial(mat)), new THREE.Points(g, new THREE.PointsMaterial({ ...mat, size: 6, sizeAttenuation: false })));
  boneLines.children.forEach(o => { o.frustumCulled = false; o.renderOrder = 9; }); boneLines.visible = state.bones; scene.add(boneLines);
  $('stats').textContent = `${(triangles / 10000).toFixed(1)} 万个三角面，${rig.names.length} 根骨骼`;
}

// ---------- 捏人：顶点、骨骼、动画一起换 ----------
let shaper, shapeDirty = 0;
function makeShapeable(rig) {
  const M = new THREE.Matrix4(), parts = [];
  for (const o of meshes) {
    const g = o.geometry, P = g.attributes.position, n = P.count, inv = o.skeleton.boneInverses[0]; M.copy(inv); const k = M.elements[0], off = [12, 13, 14].map((e, i) => M.elements[e] + rig.J[0][i]);
    const pos = new Float32Array(n * 3); for (let i = 0; i < n; i++) { pos[i * 3] = P.getX(i) * k + off[0]; pos[i * 3 + 1] = P.getY(i) * k + off[1]; pos[i * 3 + 2] = P.getZ(i) * k + off[2]; }
    const part = { name: o.material.name, mesh: o, pos, out: new Float32Array(pos), idx: g.index.array, si: g.attributes.skinIndex.array, sw: g.attributes.skinWeight.array };
    if (['skin', 'shirt', 'skirt', 'stocking'].includes(part.name)) { const N = g.attributes.normal, a = part.nrm = new Float32Array(n * 3); for (let i = 0; i < n; i++) { a[i * 3] = N.getX(i); a[i * 3 + 1] = N.getY(i); a[i * 3 + 2] = N.getZ(i); } part.outN = new Float32Array(a); g.setAttribute('normal', new THREE.BufferAttribute(part.outN, 3)); }
    g.setAttribute('position', new THREE.BufferAttribute(part.out, 3)); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, 1), 2); parts.push(part);
  }
  shaper = createShaper(parts, rig);
}
function applyShape(quick) {
  const { rig, weightsDirty } = shaper.apply(shape, { quick });
  for (const p of shaper.parts) { if (!p.dirty) continue; const a = p.mesh.geometry.attributes; a.position.needsUpdate = true; if (p.outN) a.normal.needsUpdate = true; if (weightsDirty && p.wDirty) { a.skinIndex.needsUpdate = a.skinWeight.needsUpdate = true; p.wDirty = false; } }
  anim = createAnimator(THREE, rig, anim); for (const sk of new Set(meshes.map(m => m.skeleton))) sk.boneInverses.forEach((m, i) => m.makeTranslation(-rig.J[i][0], -rig.J[i][1], -rig.J[i][2]));
  shapeDirty = 0; step(0);
}
const touch = quick => { shapeDirty = Math.max(shapeDirty, quick ? 1 : 2); };

// 换色：头发按目标色重新着色，皮肤整体乘色，瞳色只改虹膜
const COLORS = {
  hair: ['发色', [['棕黑', '#3a2620'], ['黑', '#1b1716', 1], ['栗红', '#6a3224', 1], ['焦糖', '#96643c', 1], ['亚麻金', '#cfae7c', 1], ['银灰', '#b4b1b2', 1], ['雾蓝', '#647c95', 1], ['玫瑰粉', '#cf95a2', 1]]],
  skin: ['肤色', [['自然', '#eec6ae'], ['白皙', '#f8dccb', 1], ['暖黄', '#e2b48e', 1], ['小麦', '#c89066', 1], ['深棕', '#8c5c40', 1]]],
  eye: ['瞳色', [['深棕', '#5b3a28'], ['琥珀', '#a86e30', 1], ['灰绿', '#75886a', 1], ['蓝', '#5585ad', 1], ['灰', '#868e96', 1], ['紫', '#8069a6', 1]]],
};
const soft = (c, b) => { const q = [c.r / b.r, c.g / b.g, c.b / b.b], m = (q[0] + q[1] + q[2]) / 3; return new THREE.Color(...q.map(v => v * 0.5 + m * 0.5)); };   // 只留一半色差，深肤色不会发橙
function applyLook() {
  const pick = k => { const c = COLORS[k][1][look[k]] ?? COLORS[k][1][0]; return { on: !!c[2], c: new THREE.Color(c[1]) }; }, h = pick('hair'), s = pick('skin'), e = pick('eye'), hg = (h.c.r + h.c.g + h.c.b) / 3, base = new THREE.Color('#eec6ae');
  if (h.on) h.c.lerp(new THREE.Color(hg, hg, hg), 0.34);
  for (const m of meshes) {
    const mat = m.userData.look, n = mat.name, c0 = mat.userData.base0 ??= mat.color.clone();
    if ((n === 'hair' || n === 'bangs') && mat.userData.tint) mat.userData.tint.value.set(h.c.r * 0.62, h.c.g * 0.62, h.c.b * 0.62, h.on ? 1 : 0);
    if (n === 'cap') mat.color.copy(h.on ? h.c.clone().multiplyScalar(0.42) : c0);
    if (n === 'skin') mat.color.copy(c0).multiply(s.on ? soft(s.c, base) : new THREE.Color(1, 1, 1));
    if (n === 'eyes') {
      const a = m.geometry.attributes.color, src = m.userData.col0 ??= a.array.slice(), st = a.itemSize, top = src.reduce((x, v, i) => i % st < 3 ? Math.max(x, v) : x, 0);
      for (let i = 0; i < a.count; i++) {
        const q = [0, 1, 2].map(k => src[i * st + k] / top), hi = Math.max(...q), lo = Math.min(...q), iris = Math.min(1, Math.max(0, ((hi - lo) / (hi + 1e-4) - 0.30) / 0.2)) * Math.min(1, hi / 0.02), l = Math.pow((q[0] + q[1] + q[2]) / 3 / 0.10, 0.6);
        const t = [e.c.r, e.c.g, e.c.b]; for (let k = 0; k < 3; k++) a.array[i * st + k] = e.on ? Math.min(255, Math.round((q[k] * (1 - iris) + t[k] * 0.8 * Math.min(1.4, l) * iris) * top)) : src[i * st + k];
      }
      a.needsUpdate = true;
    }
  }
}

// ---------- 模型上的拖动点 ----------
const pinBox = $('pins'), tip = $('tip'); let pins = [], grab = null;
const PAR = Object.fromEntries(PARAMS.map(p => [p.key, p]));
const say = k => { const v = Math.round(shape[k] * 100); return v ? `${PAR[k].ends[v > 0 ? 1 : 0]} ${Math.abs(v)}` : '0'; };
function buildPins() {
  for (const h of HANDLES) for (const side of h.both ? [1, -1] : [1]) {
    const p0 = [h.at[0] * side, h.at[1], h.at[2]]; let best = null, bd = 9;
    for (const p of shaper.parts) { if (p.name !== h.on) continue; for (let i = 0; i < p.n; i++) { if (h.tip && Math.floor(i / 3) % p.K !== p.K - 1) continue; const d = (p.pos[i * 3] - p0[0]) ** 2 + (p.pos[i * 3 + 1] - p0[1]) ** 2 + (p.pos[i * 3 + 2] - p0[2]) ** 2; if (d < bd) { bd = d; best = [p, i]; } } }
    const el = document.createElement('button'); el.className = 'pin'; el.tabIndex = -1; el.setAttribute('aria-hidden', 'true'); el.title = h.name; pinBox.insertBefore(el, tip);
    const pin = { h, el, part: best[0], i: best[1], pos: new THREE.Vector3(), nor: new THREE.Vector3(), shown: true }; pins.push(pin);
    el.addEventListener('pointerdown', e => { e.preventDefault(); el.setPointerCapture(e.pointerId); el.classList.add('on'); mark(); free(); placePin(pin); grab = { pin, x: e.clientX, y: e.clientY, from: { ...shape }, cols: h.keys.map(k => pull(pin, k)) }; showTip(pin); });
    el.addEventListener('pointermove', e => { if (grab?.pin !== pin) return; const dx = e.clientX - grab.x, dy = e.clientY - grab.y, d = solve(grab.cols, dx, dy); h.keys.forEach((k, j) => { shape[k] = Math.min(1, Math.max(-1, grab.from[k] + d[j])); }); touch(true); paint(h.keys); markSets(); showTip(pin); });
    const drop = () => { if (grab?.pin !== pin) return; grab = null; el.classList.remove('on'); tip.hidden = true; paint([]); touch(false); commit(); };
    el.addEventListener('pointerup', drop); el.addEventListener('pointercancel', drop); el.addEventListener('lostpointercapture', drop);
  }
}
const tq = new THREE.Vector3(), tr = new THREE.Vector3();
function blend(pin, v, dirOnly, out) {                         // 单个顶点的蒙皮（转成 three 的坐标系）
  const { part: p, i } = pin; out.set(0, 0, 0); let W = 0;
  for (let k = 0; k < 4; k++) { const w = p.sw[i * 4 + k]; if (!w) continue; const b = p.si[i * 4 + k]; W += w; tq.copy(v); if (!dirOnly) tq.sub(anim.joint[b]); tq.applyQuaternion(anim.gq[b]); if (!dirOnly) tq.add(anim.gp[b]); out.addScaledVector(tq, w); }
  out.divideScalar(W || 1); return out.set(out.x, out.z, -out.y);
}
function placePin(pin) { const { part: p, i } = pin; blend(pin, tr.fromArray(p.out, i * 3), false, pin.pos); if (p.outN) blend(pin, tr.fromArray(p.outN, i * 3), true, pin.nor); return pin; }
const px = v => { const q = v.clone().project(camera); return [(q.x + 1) / 2 * innerWidth, (1 - q.y) / 2 * innerHeight, q.z]; };
function pull(pin, key) {                                      // 参数 +1 时这个点在屏幕上往哪走、走多少像素
  const d = blend(pin, new THREE.Vector3(...shaper.response(pin.part, pin.i, key, shape)), true, new THREE.Vector3()), L = d.length(), facing = Math.abs(pin.h.at[0]) > 0.01 ? [Math.sign(px(pin.pos)[0] - px(tr.set(0, pin.pos.y, 0))[0]) * 110, 0] : [0, -110]; if (L < 1e-5) return [0, 0];
  const n = d.clone().multiplyScalar(0.01 / L), a = px(pin.pos), b = px(pin.pos.clone().add(n)), ux = (b[0] - a[0]) * 100, uy = (b[1] - a[1]) * 100, per = Math.hypot(ux, uy), full = Math.hypot(...px(pin.pos.clone().add(new THREE.Vector3(0, 0.01, 0))).slice(0, 2).map((v, i) => v - a[i])) * 100;
  if (per < full * 0.28) return pin.h.keys.length > 1 ? [0, 0] : facing;   // 正对镜头的方向看不出移动，改成往外拖或往上拖是变大
   const len = Math.max(90, per * L); return [ux / per * len, uy / per * len];
}
function solve(c, dx, dy) {                                    // 让点跟着手指走的最小二乘解
  if (c.length === 1) { const l = c[0][0] ** 2 + c[0][1] ** 2; return [l ? (dx * c[0][0] + dy * c[0][1]) / l : 0]; }
  const [a, b] = c, k = 1, aa = a[0] ** 2 + a[1] ** 2 + k, bb = b[0] ** 2 + b[1] ** 2 + k, ab = a[0] * b[0] + a[1] * b[1], u = a[0] * dx + a[1] * dy, v = b[0] * dx + b[1] * dy, D = aa * bb - ab * ab; return [(u * bb - v * ab) / D, (v * aa - u * ab) / D];
}
function showTip(pin) { tip.textContent = pin.h.keys.map(k => `${PAR[k].name} ${say(k)}`).join('，'); tip.hidden = false; }
function drawPins() {
  const on = state.pins && $('load').hidden;
  for (const pin of pins) {
    let vis = on && pin.h.tab === state.tab; if (vis) { placePin(pin); if (pin.part.outN && !(grab?.pin === pin)) vis = pin.nor.dot(tr.copy(camera.position).sub(pin.pos).normalize()) > -0.3; }
    const at = vis && px(pin.pos); if (vis && !(grab?.pin === pin)) vis = at[0] > 12 && at[0] < innerWidth - edge.right - 12 && at[1] > 12 && at[1] < innerHeight - edge.bottom - 12;
    if (vis !== pin.shown) { pin.shown = vis; pin.el.style.display = vis ? '' : 'none'; } if (!vis) continue;
    const [X, Y] = at; pin.el.style.transform = `translate(${X.toFixed(1)}px,${Y.toFixed(1)}px)`;
    if (grab?.pin === pin) { const w = tip.offsetWidth; tip.style.transform = `translate(${Math.min(innerWidth - w - 8, Math.max(8, X - w / 2)).toFixed(0)}px,${Math.max(8, Y - 58).toFixed(0)}px)`; }
  }
}

// ---------- 捏人面板 ----------
const TABS = ['body', 'face', 'feat', 'hair', 'look'], inTab = t => PARAMS.filter(p => p.tab === t), rows = {}; let undoList = [], held = null;
const snap = () => JSON.stringify({ s: KEYS.map(k => Math.round(shape[k] * 1000) / 1000), l: look });
const mark = () => { held ??= snap(); };
function commit() { const now = snap(); if (held && held !== now) { undoList.push(held); if (undoList.length > 60) undoList.shift(); } held = null; $('undo').disabled = !undoList.length; try { localStorage.setItem('cat-shape', now); } catch {} if (!$('code').hidden) $('codeText').value = toCode(); markSets(); }
function restore(t) { try { const o = JSON.parse(t); KEYS.forEach((k, i) => { const v = +o.s[i]; shape[k] = Number.isFinite(v) ? Math.min(1, Math.max(-1, v)) : 0; }); for (const k in look) look[k] = COLORS[k][1][o.l?.[k]] ? o.l[k] : 0; return true; } catch { return false; } }
function paint(hot) { for (const k in rows) { const { input, out, row } = rows[k]; input.value = Math.round(shape[k] * 100); input.style.setProperty('--v', 50 + shape[k] * 50 + '%'); out.textContent = say(k); input.setAttribute('aria-valuetext', say(k)); if (hot) { const h = hot.includes(k); row.classList.toggle('on', h); if (h && hot[0] === k) row.scrollIntoView({ block: 'nearest' }); } } }
function markSets() { const t = state.tab; [...$('sets').children].forEach((b, i) => { const p = PRESETS[t][i][1]; b.setAttribute('aria-pressed', inTab(t).every(q => Math.abs(shape[q.key] - (p[q.key] || 0)) < 0.006)); }); }
function buildTab() {
  const t = state.tab, list = $('list'), sets = $('sets'); list.textContent = sets.textContent = ''; for (const k in rows) delete rows[k]; list.setAttribute('aria-labelledby', 'tab-' + t); list.scrollTop = 0;
  document.querySelectorAll('[data-tab]').forEach(b => { b.setAttribute('aria-selected', b.dataset.tab === t); b.tabIndex = b.dataset.tab === t ? 0 : -1; });
  for (const [name, p] of PRESETS[t] || []) { const b = document.createElement('button'); b.textContent = name; b.onclick = () => { mark(); for (const q of inTab(t)) shape[q.key] = p[q.key] || 0; touch(false); paint(); commit(); }; sets.append(b); }
  for (const q of inTab(t)) {
    const row = document.createElement('label'), nm = document.createElement('span'), input = document.createElement('input'), out = document.createElement('output'); nm.textContent = q.name; Object.assign(input, { type: 'range', min: -100, max: 100, step: 1, id: 'p-' + q.key }); row.title = `${q.ends[0]} 到 ${q.ends[1]}，双击归零`;
    let sliding = false; input.addEventListener('pointerdown', () => { sliding = true; }); input.addEventListener('keydown', () => { sliding = false; });   // 拖动时在 0 附近吸住，键盘一格一格走
    input.addEventListener('input', () => { mark(); shape[q.key] = sliding && Math.abs(+input.value) < 3 ? 0 : input.value / 100; touch(true); input.style.setProperty('--v', 50 + shape[q.key] * 50 + '%'); out.textContent = say(q.key); input.setAttribute('aria-valuetext', say(q.key)); markSets(); });
    input.addEventListener('change', () => { touch(false); paint(); commit(); }); row.addEventListener('dblclick', e => { e.preventDefault(); mark(); shape[q.key] = 0; touch(false); paint(); commit(); });
    row.append(nm, input, out); list.append(row); rows[q.key] = { row, input, out };
  }
  if (t === 'look') for (const k in COLORS) {
    const h = document.createElement('h2'), g = document.createElement('div'); h.textContent = COLORS[k][0]; h.id = 'c-' + k; g.className = 'sw'; g.setAttribute('role', 'radiogroup'); g.setAttribute('aria-labelledby', h.id);
    COLORS[k][1].forEach(([n, c], i) => { const b = document.createElement('button'); b.style.setProperty('--c', c); b.setAttribute('role', 'radio'); b.setAttribute('aria-checked', look[k] === i); b.setAttribute('aria-label', n); b.title = n; b.onclick = () => { mark(); look[k] = i; applyLook(); [...g.children].forEach((e, j) => e.setAttribute('aria-checked', j === i)); commit(); }; g.append(b); }); list.append(h, g);
  }
  paint(); markSets();
}
function openTab(t, move = true) { state.tab = t; buildTab(); if (move && t !== 'look') { state.act = 'idle'; state.spin = false; moved = false; go({ body: 'front', face: 'face', feat: 'feat', hair: 'hair' }[t]); } sync(); }
$('tabs').addEventListener('click', e => { const t = e.target.dataset.tab; if (t) openTab(t); });
$('tabs').addEventListener('keydown', e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d) return; e.preventDefault(); openTab(TABS[(TABS.indexOf(state.tab) + d + TABS.length) % TABS.length]); $('tab-' + state.tab).focus(); });
$('undo').onclick = () => { const t = undoList.pop(); if (!t) return; restore(t); held = null; touch(false); applyLook(); buildTab(); commit(); };
$('reset').onclick = () => { mark(); if (state.tab === 'look') for (const k in look) look[k] = 0; else for (const q of inTab(state.tab)) shape[q.key] = 0; touch(false); applyLook(); buildTab(); commit(); };
$('t-pins').onclick = () => { state.pins = !state.pins; sync(); };
const NAMES = Object.fromEntries(PARAMS.map(p => [p.name, p.key])), LOOKN = { hair: '发色', skin: '肤色', eye: '瞳色' };
const toCode = () => [...PARAMS.filter(p => Math.round(shape[p.key] * 100)).map(p => `${p.name} ${Math.round(shape[p.key] * 100)}`), ...Object.keys(look).filter(k => look[k]).map(k => `${LOOKN[k]} ${COLORS[k][1][look[k]][0]}`)].join('，') || '全部默认';
function fromCode(t) {                                         // 认得“腰围 -40，发色 黑”这种写法，没写到的恢复默认
  const s = defaults(), l = { hair: 0, skin: 0, eye: 0 }; let n = /全部默认/.test(t) ? 1 : 0;
  for (const part of t.split(/[，,；;\n]+/)) { const m = part.trim().match(/^(\S+?)[\s:：]*([-−+]?\d+)$/); if (m && NAMES[m[1]]) { s[NAMES[m[1]]] = Math.min(1, Math.max(-1, +m[2].replace('−', '-') / 100)); n++; continue; } for (const k in LOOKN) if (part.includes(LOOKN[k])) { const i = COLORS[k][1].findIndex(c => part.trim().endsWith(c[0])); if (i >= 0) { l[k] = i; n++; } } }
  if (!n) return false; Object.assign(shape, s); Object.assign(look, l); return true;
}
$('t-code').onclick = () => { const c = $('code'); c.hidden = !c.hidden; $('t-code').setAttribute('aria-pressed', !c.hidden); $('codeMsg').textContent = ''; if (!c.hidden) $('codeText').value = toCode(); };
$('copy').onclick = async () => { const t = $('codeText'); t.value = toCode(); let ok = false; try { await navigator.clipboard.writeText(t.value); ok = true; } catch { t.focus(); t.select(); try { ok = document.execCommand('copy'); } catch {} } $('codeMsg').textContent = ok ? '已复制' : '没能自动复制，文字已选中，请手动复制'; };
$('paste').onclick = () => { mark(); if (!fromCode($('codeText').value)) { held = null; $('codeMsg').textContent = '没认出参数，写法是“腰围 -40，脸长 20”'; return; } touch(false); applyLook(); buildTab(); commit(); $('codeMsg').textContent = '已应用'; };
$('mode').addEventListener('click', e => { const m = e.target.dataset.mode; if (!m) return; document.body.dataset.mode = m; document.querySelectorAll('#mode button').forEach(b => b.setAttribute('aria-pressed', b.dataset.mode === m)); resize(); if (view) go(view, true); });

// ---------- 每帧 ----------
const weights = Object.fromEntries(ACTIONS.map(a => [a, a === 'idle' ? 1 : 0])); let clock = 0, last = 0, scroll = 0;
const innerPanel = () => innerWidth > 900 || document.body.dataset.mode === 'shape';
function step(dt) {
  clock += dt;
  let sum = 0; for (const a of ACTIONS) { const goal = a === state.act ? 1 : 0, d = dt / 0.55; weights[a] += Math.min(d, Math.max(-d, goal - weights[a])); sum += weights[a]; }
  const eased = {}; for (const a of ACTIONS) { const x = weights[a] / sum; eased[a] = x * x * (3 - 2 * x); }
  const p0 = anim.walkPhase; anim.update(clock, dt, eased, { speed: state.speed, tail: state.tail, still: state.act === 'idle' && ['face', 'feat'].includes(state.tab) && innerPanel(), blink: !(state.act === 'idle' && state.tab === 'feat' && innerPanel()) });
  scroll += (anim.walkPhase - p0) * WALK.stride * eased.walk;
  bones.forEach((b, i) => { b.quaternion.copy(anim.local[i]); b.position.copy(anim.offset[i]); }); bones[0].position.add(anim.root);
  marks.material.uniforms.off.value = scroll;
  ['l', 'r'].forEach((s, i) => { const a = anim.gp[anim.id['foot_' + s]], b = anim.gp[anim.id['ball_' + s]], y = Math.min(a.z - 0.06, b.z); blobs[i].position.x = (a.x + b.x) / 2; blobs[i].position.z = -(a.y + b.y * 1.2) / 2.2; blobs[i].material.uniforms.k.value = Math.max(0, 1 - y / 0.10); });
}
function drawBones() {
  const a = boneLines.children[0].geometry.attributes.position; bonePairs.forEach(([p, i], k) => { [p, i].forEach((j, e) => { const v = anim.gp[j]; a.setXYZ(k * 2 + e, v.x, v.z, -v.y); }); }); a.needsUpdate = true;
}
const steps = [Math.min(devicePixelRatio, 2), 1.5, 1.2, 1, 0.8].filter((v, i, l) => i === 0 || v < l[0]); let level = 0, slow = 0, frames = 0;
function frame(now) {
  requestAnimationFrame(frame); const raw = (now - last) / 1000; last = now; const dt = Math.min(0.05, Math.max(0, raw));
  if (!anim || document.hidden) return;
  if (shapeDirty) applyShape(shapeDirty === 1); if (!state.pause && !grab) step(dt);   // 拖动点时动作定住，点才跟手
  if (tween) { tween.t = Math.min(1, tween.t + dt / 0.8); const e = 1 - (1 - tween.t) ** 3, m = THREE.MathUtils.lerp, s = new THREE.Spherical(m(tween.s0.radius, tween.s1.radius, e), m(tween.s0.phi, tween.s1.phi, e), tween.s0.theta + tween.dt * e);
    controls.target.lerpVectors(tween.t0, tween.t1, e); camera.position.setFromSpherical(s).add(controls.target); if (tween.t === 1) tween = null; }
  controls.autoRotate = state.spin; controls.update(dt); if (state.bones) drawBones();
  drawPins(); renderer.render(scene, camera);
  if (++frames > 40 && raw < 0.5) { slow = slow * 0.95 + raw * 0.05; if (slow > 0.030 && frames > 90 && level < steps.length - 1) { level++; renderer.setPixelRatio(steps[level]); resize(); frames = 0; slow = 0; } }   // 卡顿时自动降清晰度
}

// ---------- 控件 ----------
function sync() {
  document.querySelectorAll('[data-act]').forEach(b => b.setAttribute('aria-pressed', b.dataset.act === state.act));
  document.querySelectorAll('[data-tog]').forEach(b => b.setAttribute('aria-pressed', !!state[b.dataset.tog]));
  document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', b.dataset.view === view));
  $('t-pins').setAttribute('aria-pressed', state.pins); $('speed').value = state.speed; $('tail').value = state.tail; $('speed').disabled = state.act !== 'walk';
  if (boneLines) boneLines.visible = state.bones; meshes.forEach(m => { m.material = state.wire && m.userData.look.name !== 'cornea' ? clay : m.userData.look; }); wires.forEach(w => { w.visible = state.wire; });
}
$('actions').addEventListener('click', e => { const a = e.target.dataset.act; if (a) { state.act = a; state.pause = false; sync(); } });
$('toggles').addEventListener('click', e => { const k = e.target.dataset.tog; if (k) { state[k] = !state[k]; sync(); if (k === 'bones' && anim) drawBones(); if (k === 'spin' && state.spin) free(); } });
$('views').addEventListener('click', e => { const v = e.target.dataset.view; if (v) { moved = false; state.spin = false; go(v); sync(); } });
$('speed').addEventListener('input', e => { state.speed = +e.target.value; }); $('tail').addEventListener('input', e => { state.tail = +e.target.value; });
canvas.addEventListener('keydown', e => {                     // 方向键旋转，加减键缩放
  const turn = { ArrowLeft: [0.12, 0], ArrowRight: [-0.12, 0], ArrowUp: [0, -0.08], ArrowDown: [0, 0.08] }[e.key], zoom = { '+': 0.9, '=': 0.9, '-': 1.11 }[e.key];
  if (!turn && !zoom) return; e.preventDefault(); free();
  const sp = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target)), clamp = THREE.MathUtils.clamp;
  if (turn) { sp.theta += turn[0]; sp.phi = clamp(sp.phi + turn[1], controls.minPolarAngle, controls.maxPolarAngle); } else sp.radius = clamp(sp.radius * zoom, controls.minDistance, controls.maxDistance);
  camera.position.setFromSpherical(sp).add(controls.target);
});

async function start(saved) {
  let kept = saved?.shape; try { kept ??= localStorage.getItem('cat-shape'); } catch {} if (kept) restore(kept);
  if (saved && typeof saved === 'object') for (const k in state) if (typeof saved[k] === typeof state[k]) state[k] = saved[k];
  if (!ACTIONS.includes(state.act)) state.act = 'idle'; for (const a of ACTIONS) weights[a] = a === state.act ? 1 : 0;
  renderer.setPixelRatio(steps[0]); sync(); resize(); if (!TABS.includes(state.tab)) state.tab = 'body'; buildTab(); go('front', true); requestAnimationFrame(frame);
  try { await load(); applyLook(); sync(); go({ face: 'face', feat: 'feat', hair: 'hair' }[state.tab] ?? 'front', true); step(1 / 60); for (let i = 0; i < 50; i++) step(1 / 60); $('load').hidden = true; }
  catch (err) { console.error(err); $('msg').textContent = '模型没有载入成功，请刷新页面再试一次。'; }
}
window.viewer = { turn(d) { const v = camera.position.clone().sub(controls.target); v.applyAxisAngle(new THREE.Vector3(0, 1, 0), d * Math.PI / 180); camera.position.copy(controls.target).add(v); controls.update(); }, shape, look, applyLook, openTab, get pins() { return pins; }, setShape(p) { Object.assign(shape, defaults(), p); applyShape(false); paint(); markSets(); }, scene, flat: c => new THREE.MeshBasicMaterial({ color: c, side: THREE.DoubleSide, toneMapped: false }), state, sync, step, go, get anim() { return anim; }, camera, controls, renderer, get ready() { return $('load').hidden; } };
const hot = window.claude?.hot; hot?.snapshot?.(() => ({ ...state, shape: snap() })); hot?.ready ? hot.ready(start) : start(hot?.data);
