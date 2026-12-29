// 骨骼动画核心：步态、两骨逆向运动学、尾巴波动、裙摆避让、头发惯性、眨眼。
// 网页和离线自检用的是同一份文件。坐标系：x = 角色左侧，y = 身后，z = 向上，单位米。
const RAD = Math.PI / 180, TAU = Math.PI * 2;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const frac = x => x - Math.floor(x);
// 分段平滑插值：keys = [[x, y], ...]
function curve(keys, x) {
  if (x <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) if (x <= keys[i][0]) {
    const [a, ya] = keys[i - 1], [b, yb] = keys[i]; return lerp(ya, yb, smooth(a, b, x));
  }
  return keys[keys.length - 1][1];
}
const hermite = (p0, v0, p1, v1, t) => {
  const t2 = t * t, t3 = t2 * t;
  return (2 * t3 - 3 * t2 + 1) * p0 + (t3 - 2 * t2 + t) * v0 + (3 * t2 - 2 * t3) * p1 + (t3 - t2) * v1;
};

export const ACTIONS = ['idle', 'walk', 'hip', 'wave'];
export const WALK = { stride: 0.84, period: 1.08 };   // 一个完整步态周期走多远、多久

export function createAnimator(THREE, rig, prev = null) {   // prev：换体型时沿用上一份的运动状态
  const { names, parent, J } = rig, N = names.length, id = {};
  names.forEach((n, i) => { id[n] = i; });
  const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), Q = () => new THREE.Quaternion();
  const X = V(1, 0, 0), NX = V(-1, 0, 0), Y = V(0, 1, 0), Z = V(0, 0, 1);
  const joint = names.map((n, i) => V(...J[i]));
  const at = n => joint[id[n]];
  const offset = names.map((n, i) => parent[i] < 0 ? joint[i].clone() : joint[i].clone().sub(joint[parent[i]]));
  const local = names.map(Q), gq = names.map(Q), gp = names.map((n, i) => joint[i].clone());
  const root = V();                                    // 骨盆平移
  const ax = (v, a) => Q().setFromAxisAngle(v, a);
  const euler = (x, y, z) => ax(Z, z).multiply(ax(Y, y)).multiply(ax(X, x));
  const setG = (n, q) => { const i = id[n]; local[i].copy(q).premultiply(gq[parent[i]].clone().invert()); fk(i); };
  const setL = (n, q) => { local[id[n]].copy(q); fk(id[n]); };
  function fk(i) {
    const p = parent[i];
    if (p < 0) { gq[i].copy(local[i]); gp[i].copy(offset[i]).add(root); return; }
    gq[i].multiplyQuaternions(gq[p], local[i]); gp[i].copy(offset[i]).applyQuaternion(gq[p]).add(gp[p]);
  }
  const frame = (dir, ref) => {                        // 用方向 + 参考轴建立正交基
    const a = dir.clone().normalize(), b = ref.clone().addScaledVector(a, -ref.dot(a)).normalize();
    return new THREE.Matrix4().makeBasis(a, b, V().crossVectors(a, b));
  };
  const between = (d0, r0, d1, r1) => Q().setFromRotationMatrix(frame(d1, r1).multiply(frame(d0, r0).transpose()));
  const S = ['l', 'r'], sg = { l: 1, r: -1 };

  // ---------- 静止姿态里量出来的常数 ----------
  const leg = {}, arm = {};
  for (const s of S) {
    const h = at('thigh_' + s), k = at('calf_' + s), a = at('foot_' + s), b = at('ball_' + s);
    const d1 = k.clone().sub(h), d2 = a.clone().sub(k), side = V(1, 0, 0);
    leg[s] = { l1: d1.length(), l2: d2.length(), d1, d2, side, ankle: a, ball: b.clone().sub(a), heel: V(0, 0.036, -a.z), toeOut: Math.atan2(Math.abs(b.x - a.x), a.y - b.y) };
    const u = at('upperarm_' + s), e = at('lowerarm_' + s), w = at('hand_' + s);
    const f1 = e.clone().sub(u), f2 = w.clone().sub(e), hinge = V().crossVectors(f1, f2).normalize();
    const fing = at('middle_01_' + s).clone().sub(w).normalize(), across = at('index_01_' + s).clone().sub(at('pinky_01_' + s)).normalize();
    const palm = V().crossVectors(fing, across).normalize(); if (palm.x * sg[s] > 0) palm.negate();
    const curl = V().crossVectors(fing, palm).normalize();     // 绕它正转 = 手指向掌心弯
    arm[s] = { l1: f1.length(), l2: f2.length(), d1: f1, d2: f2, hinge, bend0: f1.angleTo(f2), abd0: Math.atan2(f1.x * sg[s], -f1.z), fing, palm, curl };
  }

  // ---------- 动作 ----------
  const base = () => ({
    pos: [0, 0, 0], rot: [0, 0, 0], spine: [0, 0, 0], neck: [0, 0, 0], head: [0, 0, 0], clav: { l: 0, r: 0 },
    foot: { l: null, r: null }, arm: { l: null, r: null }, lid: 0.13, hairOut: { l: 0, r: 0 }, tail: { a0: 38, a1: 74, a2: 30, yaw: 26, freq: 0.42, k: 1.9, lift: 0 },
  });
  const stand = (s, x, y, yaw) => ({ p: [x * sg[s], y, leg[s].ankle.z], pitch: 0, toe: 0, yaw, load: 1 });
  const hang = (abd, swing, bend, twist, extra = {}) => ({ abd, swing, bend, twist, curl: 24, wrist: 6, ...extra });

  function idle(t) {
    const P = base(), w = Math.sin(t * TAU / 7.5), br = Math.sin(t * TAU / 3.6);
    P.pos = [0.010 * w, 0, 0.004]; P.rot = [0, -1.6 * w, 1.2 * Math.sin(t * TAU / 9)];
    P.spine = [-0.7 * br, 2.2 * w, -1.5 * Math.sin(t * TAU / 9)];
    P.neck = [0.6 * br, 0.6 * w, 0]; P.head = [1.5 + 1.2 * Math.sin(t * 0.53), 2.4 * Math.sin(t * 0.41 + 1), 5 * Math.sin(t * 0.37)];
    P.clav = { l: 0.5 + 0.5 * br, r: 0.5 + 0.5 * br };
    P.foot = { l: stand('l', 0.070, 0.004, 0), r: stand('r', 0.070, 0.010, 0) };
    P.arm = { l: hang(13.5 + 0.5 * br, -5 + w, 13, 6), r: hang(13.5 + 0.5 * br, -4 - w, 15, 6) };
    return P;
  }

  // 一只脚在步态周期 p∈[0,1) 的位置：脚跟着地 → 放平 → 前掌蹬离 → 摆动
  const STANCE = 0.61, HS = -17, TO = 47;
  function gait(s, p, stride, x) {
    const L = leg[s], yBase = q => -0.300 * stride + 0.012 + stride * q;
    const heelPivot = (q, a) => { const c = Math.cos(a), n = Math.sin(a), hy = L.heel.y, hz = L.heel.z; return [yBase(q) + hy - (hy * c - hz * n), -(hy * n + hz * c)]; };
    const ballPivot = (q, a) => { const c = Math.cos(a), n = Math.sin(a), by = -L.ball.y, bz = -L.ball.z; return [yBase(q) + L.ball.y + (by * c - bz * n), L.ankle.z + L.ball.z + (by * n + bz * c) + 0.0075 * smooth(0, 38 * RAD, a)]; };
    let pitch, toe = 0, y, z;
    if (p < STANCE) {
      if (p < 0.09) { pitch = HS * (1 - smooth(-0.045, 0.09, p)) / (1 - smooth(-0.045, 0.09, 0)); [y, z] = heelPivot(p, pitch * RAD); }
      else { pitch = TO * Math.pow(clamp((p - 0.33) / (STANCE - 0.33), 0, 1), 1.75); [y, z] = ballPivot(p, pitch * RAD); toe = -pitch; }
    } else {
      const u = (p - STANCE) / (1 - STANCE), k = 1 - STANCE, a = ballPivot(STANCE, TO * RAD), b = heelPivot(0, HS * RAD);
      pitch = curve([[0, TO], [0.16, 56], [0.62, 4], [0.9, HS], [1, HS]], u); toe = -TO * (1 - smooth(0, 0.28, u)) + 6 * Math.sin(Math.PI * u);
      y = hermite(a[0], stride * k * 1.0, b[0], stride * k * 0.6, u);
      z = hermite(a[1], 0.26, b[1], -0.09, u) + 0.026 * Math.sin(Math.PI * u);
    }
    return { p: [x * sg[s], y, z], pitch, toe, yaw: -4, load: p < STANCE ? 1 - smooth(0.42, STANCE, p) : smooth(0.86, 1, p) };
  }
  function walk(t, ph) {
    const P = base(), c = Math.cos, st = WALK.stride, a = TAU * ph;
    P.pos = [0.019 * c(a - TAU * 0.27), 0, 0.003];
    P.rot = [2.0, -3.8 * c(a - TAU * 0.21), -5.5 * c(a)];
    P.spine = [-1.0 + 0.8 * c(2 * a), 5.2 * c(a - TAU * 0.21), 10.5 * c(a)];
    P.neck = [0, -0.6 * c(a - TAU * 0.21), -2.5 * c(a)]; P.head = [0.8 - 0.8 * c(2 * a - 0.6), -0.8 * c(a - TAU * 0.21), -2.5 * c(a)];
    P.foot = { l: gait('l', frac(ph), st, 0.064), r: gait('r', frac(ph + 0.5), st, 0.064) };
    const sl = -c(a - 0.25), sr = c(a - 0.25);
    P.arm = { l: hang(14.5, -5 + 14 * sl, 15 + 6 * sl, 6, { curl: 24 }), r: hang(14.5, -5 + 14 * sr, 15 + 6 * sr, 6, { curl: 24 }) };
    P.tail = { a0: 30, a1: 52, a2: -8, yaw: 30, freq: 1 / WALK.period, k: 2.1, lift: 1, phase: ph };
    return P;
  }
  function hip(t) {                                     // 参考图正面：一手叉腰，重心偏一侧
    const P = idle(t), br = Math.sin(t * TAU / 3.6), w = Math.sin(t * TAU / 8);
    P.pos = [-0.022, 0, 0.004]; P.rot = [0, 3.2, 3]; P.spine = [-0.7 * br - 0.5, -6.0 + 0.6 * w, -4 + w];
    P.head = [2 + Math.sin(t * 0.6), 5 + 1.5 * w, 7 * Math.sin(t * 0.33)]; P.clav = { l: 3, r: 0 };
    P.foot = { l: stand('l', 0.078, -0.045, 5), r: stand('r', 0.058, 0.016, 0) };
    P.arm.l = { near: 'hip', ik: [0.201, 0.054, 1.030], pole: [1, 0.62, -0.15], fing: [-0.30, 0.56, -0.76], palm: [-0.93, -0.32, 0.12], curl: 12 };
    P.arm.r = hang(16, -3, 16, 6); P.lid = 0.17; P.hairOut = { l: 2, r: 0 };
    P.tail = { a0: 40, a1: 70, a2: 10, yaw: 34, freq: 0.36, k: 2.2, lift: 0 };
    return P;
  }
  function wave(t) {
    const P = idle(t), s = Math.sin(t * TAU * 1.25), e = Math.sin(t * TAU * 1.25 - 0.7);
    P.spine[1] += 2.2; P.head = [0, -5, -5 + 1.5 * s]; P.clav = { l: 0.5, r: 6 };
    P.arm.r = { near: 'wave', ik: [-0.345 - 0.045 * s, -0.150, 1.485], pole: [-0.55, 0.25, -1], fing: [-0.05 - 0.34 * e, -0.10, 1], palm: [0.10, -1, -0.08], curl: -6 };
    P.lid = 0.08; P.hairOut = { l: 0, r: 11 }; P.tail = { a0: 32, a1: 60, a2: -18, yaw: 40, freq: 0.62, k: 2.2, lift: 0 };
    return P;
  }
  const make = { idle, walk, hip, wave };

  // ---------- 求解 ----------
  const mixQ = (list) => { const q = Q().copy(list[0][1]); let w = list[0][0]; for (const [k, r] of list.slice(1)) { w += k; q.slerp(r, k / w); } return q; };
  function twoBone(H, T, L, pole, d1, d2, ref1, ref2) { // 返回两根骨的全局旋转；ref = 静止姿态的弯曲轴
    const D = T.clone().sub(H), dist = clamp(D.length(), 0.05, (L.l1 + L.l2) * 0.9995), n = D.clone().normalize();
    const p = pole.clone().addScaledVector(n, -pole.dot(n)).normalize(), x = (L.l1 * L.l1 - L.l2 * L.l2 + dist * dist) / (2 * dist), h = Math.sqrt(Math.max(0, L.l1 * L.l1 - x * x));
    const K = H.clone().addScaledVector(n, x).addScaledVector(p, h), E = H.clone().addScaledVector(n, dist), axis = V().crossVectors(n, p).normalize();
    return [between(d1, ref1, K.clone().sub(H), axis), between(d2, ref2, E.clone().sub(K), axis), dist];
  }
  function solveArm(s, A) {
    const a = arm[s], g = sg[s], c = gq[id['clavicle_' + s]], out = {};
    let Gu, Gl, Gh;
    if (A.ik) {
      const H = offset[id['upperarm_' + s]].clone().applyQuaternion(c).add(gp[id['clavicle_' + s]]), T = V(...A.ik).add(V(0, 0, 0.092)).add(V(...(rig.ik?.[A.near] ?? [0, 0, 0])));   // 手的落点随体型移动
      T.sub(joint[id.pelvis]).applyQuaternion(gq[id.pelvis]).add(gp[id.pelvis]);
      const pole = V(...A.pole), n = a.hinge.clone().negate();
      [Gu, Gl] = twoBone(H, T, a, pole, a.d1, a.d2, n, n);
      Gh = between(a.fing, a.palm, V(...A.fing), V(...A.palm));
      // 前臂分担一半手腕扭转，避免手腕拧成麻花
      const rel = Gl.clone().invert().multiply(Gh), d = a.d2.clone().normalize(), dot = rel.x * d.x + rel.y * d.y + rel.z * d.z;
      let tw = 2 * Math.atan2(dot, rel.w); if (tw > Math.PI) tw -= TAU; if (tw < -Math.PI) tw += TAU;
      Gl.multiply(ax(d, clamp(tw * 0.5, -1.0, 1.0)));
    } else {
      const u = a.d1.clone().normalize();
      Gu = c.clone().multiply(ax(X, -A.swing * RAD)).multiply(ax(Y, g * (a.abd0 - (A.abd + (rig.abd || 0)) * RAD))).multiply(ax(u, g * A.twist * RAD));
      Gl = Gu.clone().multiply(ax(a.hinge, A.bend * RAD - a.bend0)); Gh = Gl.clone().multiply(ax(a.curl, A.wrist * RAD));
    }
    out.u = c.clone().invert().multiply(Gu); out.l = Gu.clone().invert().multiply(Gl); out.h = Gl.clone().invert().multiply(Gh); out.curl = A.curl; return out;
  }

  // 裙摆：把大腿（蒙皮后的采样点）投到裙摆高度，求凸包，让 16 根裙骨至少张开到凸包外
  const NS = 16, skH = [], skE = [], skA = new Float64Array(NS), DIR = 48, dirs = [];
  for (let i = 0; i < NS; i++) { const n = String(i).padStart(2, '0'); skH.push(at('skirt_' + n)); skE.push(V(...rig.skirtEnd[i])); }
  for (let i = 0; i < DIR; i++) dirs.push([Math.sin(TAU * i / DIR), -Math.cos(TAU * i / DIR)]);
  const zh = skH[0].z, ze = skE[0].z, cy = 0.004, MARGIN = 0.0092, sup = new Float64Array(DIR);
  const hingeR = phi => { const f = frac(phi / TAU) * NS, i = Math.floor(f) % NS, j = (i + 1) % NS, r = k => Math.hypot(skH[k].x, skH[k].y - cy); return lerp(r(i), r(j), f - Math.floor(f)); };
  const restR = skE.map(e => Math.hypot(e.x, e.y - cy)), ARC = 96, SLIDE = 0.65, arcR = new Float64Array(ARC + 1), arcL = new Float64Array(ARC + 1), hemX = new Float64Array(NS), hemY = new Float64Array(NS);
  const restL = (() => { const c = [0]; for (let k = 0; k < NS; k++) { const i = (k + NS / 2) % NS, j = (i + 1) % NS; c.push(c[k] + Math.hypot(skE[j].x - skE[i].x, skE[j].y - skE[i].y)); } return skE.map((_, i) => c[(i + NS / 2) % NS] / c[NS]); })();
  function skirt() {
    const pi = id.pelvis, inv = gq[pi].clone().invert(), v = V(), acc = V(), tmp = V(); sup.fill(0);
    for (const s of rig.thighSamples) {
      acc.set(0, 0, 0);
      for (let k = 0; k < s.b.length; k++) { const b = s.b[k]; tmp.set(...s.p).sub(joint[b]).applyQuaternion(gq[b]).add(gp[b]); acc.addScaledVector(tmp, s.w[k]); }
      v.copy(acc).sub(gp[pi]).applyQuaternion(inv).add(joint[pi]);
      if (v.z > zh - 0.020 || v.z < ze - 0.004) continue;
      const x = v.x, y = v.y - cy, r = Math.hypot(x, y), phi = Math.atan2(x, -y), rh = hingeR(phi), k = (zh - ze) / (zh - v.z);
      const e = Math.min(rh + (r + 0.0025 - rh) * k + MARGIN - 0.0025, r + 0.05), qx = x / r * e, qy = y / r * e;
      for (let d = 0; d < DIR; d++) { const h = qx * dirs[d][0] + qy * dirs[d][1]; if (h > sup[d]) sup[d] = h; }
    }
    const need = f => { const ux = Math.sin(f), uy = -Math.cos(f); let rho = 9; for (let d = 0; d < DIR; d++) { const c = ux * dirs[d][0] + uy * dirs[d][1]; if (c > 0.15) rho = Math.min(rho, sup[d] / c); } return rho; };
    const rest = f => { const t = frac(f / TAU) * NS, i = Math.floor(t) % NS; return lerp(restR[i], restR[(i + 1) % NS], t - Math.floor(t)); };
    // 裙边要走的整圈曲线（从后中开始），按弧长把 16 根裙骨摊开：布料会绕着身体滑动，不会只在大腿前面被拉长
    for (let k = 0; k <= ARC; k++) { const f = Math.PI + TAU * k / ARC, r = Math.max(need(f), rest(f) * 0.955); arcR[k] = r; if (k) arcL[k] = arcL[k - 1] + Math.hypot(r - arcR[k - 1], r * TAU / ARC); }
    for (let i = 0; i < NS; i++) {
      const frac0 = restL[i] * arcL[ARC]; let k = 1; while (k < ARC && arcL[k] < frac0) k++;
      const own = frac((i + NS / 2) / NS) * TAU, even = TAU * (k - 1 + (frac0 - arcL[k - 1]) / (arcL[k] - arcL[k - 1])) / ARC, f = Math.PI + lerp(own, even, SLIDE), r = Math.max(need(f), rest(f) * 0.955);
      hemX[i] = Math.sin(f) * r; hemY[i] = -Math.cos(f) * r;
    }
    // 相邻两根裙骨之间的布面比弧面略凹，凹进大腿的地方把两侧一起外推
    for (let it = 0; it < 4; it++) for (let i = 0; i < NS; i++) {
      const j = (i + 1) % NS, ex = hemX[j] - hemX[i], ey = hemY[j] - hemY[i], l = Math.hypot(ex, ey), nx = -ey / l * -1, ny = -ex / l, s = Math.sign(nx * hemX[i] + ny * hemY[i]) || 1;
      let h = 0; const a = Math.atan2(nx * s, -ny * s), t = frac(a / TAU) * DIR, d = Math.floor(t) % DIR; h = lerp(sup[d], sup[(d + 1) % DIR], t - Math.floor(t));
      const lack = h - 0.0022 - (nx * s * hemX[i] + ny * s * hemY[i]); if (lack > 0) { hemX[i] += nx * s * lack; hemY[i] += ny * s * lack; hemX[j] += nx * s * lack; hemY[j] += ny * s * lack; }
    }
    for (let i = 0; i < NS; i++) {
      const a = skE[i].clone().sub(skH[i]).normalize(), b = V(hemX[i], hemY[i] + cy, ze).sub(skH[i]).normalize();
      skA[i] = Math.acos(clamp(a.dot(b), -1, 1)); setL('skirt_' + String(i).padStart(2, '0'), new THREE.Quaternion().setFromUnitVectors(a, b));
    }
  }

  // 尾巴、头发的弹簧状态
  const NT = rig.nTail, tail = Array.from({ length: NT }, () => ({ a: 50, b: 0, va: 0, vb: 0 })), hairC = ['bl', 'bc', 'br', 'fl', 'fr'];
  const hair = Object.fromEntries(hairC.map(c => [c, [0, 1, 2].map(() => ({ x: 0, y: 0, vx: 0, vy: 0 }))]));
  let tailPhase = 0, prevChest = null, prevVel = V(), started = false, walkPhase = 0, still = 0, nextBlink = 1.4, blinkT = -1, seed = 7, prevYaw = 0;
  if (prev) { const p = prev.carry(); ({ tailPhase, walkPhase, nextBlink, blinkT, seed, prevYaw, still } = p); started = p.started; prevVel.copy(p.prevVel); p.tail.forEach((o, i) => Object.assign(tail[i], o)); for (const c of hairC) p.hair[c].forEach((o, i) => Object.assign(hair[c][i], o)); prev = null; }
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const spring = (o, k, v, target, w, z, dt) => { const acc = w * w * (target - o[k]) - 2 * z * w * o[v]; o[v] += acc * dt; o[k] += o[v] * dt; };

  function pelvisHeight(foot, load) {                  // 两条腿各自允许的最高骨盆高度，取平滑最小值
    let a = 0; const k = 90;
    for (const s of S) {
      const h = offset[id['thigh_' + s]].clone().applyQuaternion(gq[id.pelvis]).add(gp[id.pelvis]), f = foot(s), L = (leg[s].l1 + leg[s].l2) * 0.9965;
      const z = f[2] + Math.sqrt(Math.max(0.01, L * L - (h.x - f[0]) ** 2 - (h.y - f[1]) ** 2)) - h.z + (1 - load(s)) * 0.05; a += Math.exp(-k * z);
    }
    return -Math.log(a) / k;
  }
  function update(t, dt, weights, opt = {}) {
    const amp = opt.tail ?? 1, speed = opt.speed ?? 1; dt = clamp(dt, 0, 1 / 20); walkPhase += dt * speed / WALK.period;
    const list = ACTIONS.filter(a => (weights[a] || 0) > 1e-4).map(a => [weights[a], make[a](t, walkPhase)]), W = list.reduce((s, l) => s + l[0], 0);
    const mix = f => list.reduce((s, [w, P]) => s + w * f(P), 0) / W, mix3 = f => [0, 1, 2].map(i => mix(P => f(P)[i]));
    // 躯干
    const r = mix3(P => P.rot).map(d => d * RAD), pos = mix3(P => P.pos); root.set(pos[0], pos[1], 0); setL('pelvis', euler(...r));
    root.z = pos[2] + pelvisHeight(s => mix3(P => P.foot[s].p), s => mix(P => P.foot[s].load)); setL('pelvis', euler(...r));
    const sp = mix3(P => P.spine), wgt = [0.12, 0.16, 0.20, 0.27, 0.25];
    wgt.forEach((k, i) => setL('spine_0' + (i + 1), euler(...sp.map(d => d * RAD * k))));
    still += ((opt.still ? 1 : 0) - still) * Math.min(1, dt * 5); const calm = 1 - 0.92 * still, nk = mix3(P => P.neck).map(v => v * calm), hd = mix3(P => P.head).map(v => v * calm);
    setL('neck_01', euler(...nk.map(d => d * RAD))); setL('neck_02', euler(...hd.map(d => d * RAD * 0.4))); setL('head', euler(...hd.map(d => d * RAD * 0.6)));
    const busy = list.length > 1 ? 1 - list.reduce((m, l) => Math.max(m, l[0]), 0) / W : 0, step = weights.walk ? busy : 0;   // 切换动作时，手臂外让、脚略抬，避免蹭到裙子和地面
    // 手臂
    for (const s of S) {
      setL('clavicle_' + s, ax(Y, -sg[s] * mix(P => P.clav[s]) * RAD));
      const A = list.map(([w, P]) => [w, solveArm(s, P.arm[s])]);
      setL('upperarm_' + s, ax(Y, -sg[s] * busy * 34 * RAD).multiply(mixQ(A.map(([w, a]) => [w, a.u])))); setL('lowerarm_' + s, mixQ(A.map(([w, a]) => [w, a.l]))); setL('hand_' + s, mixQ(A.map(([w, a]) => [w, a.h])));
      const curl = A.reduce((q, [w, a]) => q + w * a.curl, 0) / W;
      ['index', 'middle', 'ring', 'pinky'].forEach((f, j) => [0.55, 1, 0.7].forEach((k, i) => setL(`${f}_0${i + 1}_${s}`, ax(arm[s].curl, curl * k * (0.8 + 0.12 * j) * RAD))));
      [1, 2, 3].forEach(i => setL(`thumb_0${i}_${s}`, ax(arm[s].curl, curl * 0.18 * RAD)));
    }
    // 腿：脚掌目标 → 两骨 IK
    for (const s of S) {
      const L = leg[s], f = k => mix(P => P.foot[s][k]), T = V(...mix3(P => P.foot[s].p)); T.z += 0.05 * step * smooth(0, 25, Math.abs(f('pitch'))) + 0.006 * step; const yaw = -sg[s] * f('yaw') * RAD * -1;
      setL('thigh_' + s, Q()); const H = gp[id['thigh_' + s]].clone(), fwd = V(sg[s] * 0.10, -1, 0).applyQuaternion(gq[id.pelvis]);
      const [Gt, Gc] = twoBone(H, T, L, fwd, L.d1, L.d2, NX, NX);
      setG('thigh_' + s, Gt); setG('calf_' + s, Gc); setG('foot_' + s, ax(Z, yaw).multiply(ax(X, f('pitch') * RAD))); setL('ball_' + s, ax(X, f('toe') * RAD));
    }
    skirt();
    // 尾巴：行波目标 + 弹簧，根部稳、尾尖活
    const tp = k => mix(P => P.tail[k]); tailPhase += dt * TAU * tp('freq') * (0.55 + 0.45 * speed);
    const pyaw = r[2] / RAD, first = !started;
    for (let i = 0; i < NT; i++) {
      const u = i / (NT - 1), al = curve([[0, tp('a0')], [0.45, tp('a1')], [1, tp('a2')]], u) + 6 * amp * u * Math.sin(tailPhase * 2 - u * 3.2);
      const be = amp * tp('yaw') * Math.pow(u, 0.85) * Math.sin(tailPhase - u * tp('k') * 1.35) - 0.5 * pyaw * u, o = tail[i];
      if (first) { o.a = al; o.b = be; } else { const w = lerp(16, 9, u); spring(o, 'a', 'va', al, w, 0.75, dt); spring(o, 'b', 'vb', be, w, 0.7, dt); }
    }
    let pq = Q(); for (let i = 0; i < NT; i++) { const g = ax(Z, -tail[i].b * RAD).multiply(ax(X, (rig.tailDrop - tail[i].a) * RAD)); setL('tail_' + String(i).padStart(2, '0'), pq.clone().invert().multiply(g)); pq = g; }
    // 头发：胸口加速度驱动的阻尼摆，只允许向外荡，避免荡进身体
    const ch = gp[id.spine_05].clone(), cq = gq[id.spine_05], e = new THREE.Euler().setFromQuaternion(cq, 'ZYX'); if (first || !prevChest) { prevChest = ch.clone(); prevVel.set(0, 0, 0); }
    const vel = dt > 0 ? ch.clone().sub(prevChest).divideScalar(dt) : V(), accel = dt > 0 ? vel.clone().sub(prevVel).divideScalar(dt) : V(); prevChest.copy(ch); prevVel.copy(first ? V() : vel);
    const wind = weights.walk ? clamp(weights.walk / W, 0, 1) * speed : 0;
    for (const c of hairC) {
      const front = c[0] === 'f', side = c === 'bl' || c === 'fl' ? 1 : c === 'bc' ? 0 : -1;
      hair[c].forEach((o, i) => {
        const g = [0.55, 0.3, 0.25][i], tx = -e.x / RAD * g + (front ? -0.6 : 1.4) * wind - (front && i === 0 ? mix(P => P.hairOut[c[1]]) : 0) - clamp(accel.y, -6, 6) * 0.25, ty = -e.y / RAD * g + clamp(accel.x, -4, 4) * 0.55 + 0.5 * Math.sin(t * 1.1 + i + side);
        if (first) { o.x = tx; o.y = ty; } else { spring(o, 'x', 'vx', tx, 9 - 1.5 * i, 0.5, dt); spring(o, 'y', 'vy', ty, 8 - 1.5 * i, 0.45, dt); }
        const x = front ? clamp(o.x, -13, 0.0) : clamp(o.x, 0.0, 9), y = clamp(o.y, -4, 4);  // 前面的只能往前荡，后面的只能往后荡
        setL(`hair_${c}_${i}`, euler(x * RAD, y * RAD, 0));
      });
    }
    // 眼睛
    if (t > nextBlink) { blinkT = t; nextBlink = t + 2.2 + 3.2 * rnd(); }
    const b = t - blinkT, bl = b >= 0 && b < 0.22 && blinkT >= 0 ? Math.sin(Math.PI * clamp(b / 0.22, 0, 1)) : 0, lid = lerp(clamp(mix(P => P.lid) + (rig.lidBias || 0), -0.05, 0.9), 1, opt.blink === false ? 0 : bl);
    const ey = -hd[2] * 0.35 + 2 * calm * Math.sin(t * 0.7), ex = -hd[0] * 0.4;
    for (const s of S) { setL('lid_' + s, ax(X, lid * rig.lidClose[s])); setL('eye_' + s, euler(ex * RAD, 0, ey * RAD)); }
    started = true;
  }
  const carry = () => ({ tailPhase, walkPhase, nextBlink, blinkT, seed, prevYaw, still, started, prevVel, tail, hair });
  return { carry, update, local, root, offset, gq, gp, joint, id, get walkPhase() { return walkPhase; }, set walkPhase(v) { walkPhase = v; }, tail, skA };
}
