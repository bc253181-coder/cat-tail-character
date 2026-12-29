// 捏人核心：每个参数是一个空间变形场，身体、衣服、头发、骨骼都用同一个场移动，所以衣服不会和身体脱开。
// 网页和离线自检用同一份文件。坐标系：x = 角色左侧，y = 身后，z = 向上，单位米。参数范围 -1 到 1，0 = 默认形象。
const ss = (a, b, x) => { let t = (x - a) / (b - a); t = t < 0 ? 0 : t > 1 ? 1 : t; return t * t * (3 - 2 * t); };
const bell = (x, c, w) => { const t = (x - c) / w; return Math.exp(-t * t); };
const EX = 0.0311, EY = -0.0758, EZ = 1.6719, MZ = 1.602, HC = [0, 0.0045, 1.6149];
const FACE = 1, HAIR = 2, CLOTH = 4, SOCK = 8, TAIL = 16, ALL = 15;
const KIND = { skin: FACE, eyes: FACE, cornea: FACE, caruncle: FACE, lash: FACE, brow: FACE, cap: FACE | HAIR, hair: HAIR, bangs: HAIR, shirt: CLOTH, buttons: CLOTH, skirt: CLOTH, shorts: CLOTH, stocking: SOCK, band: SOCK, tail: TAIL };
export const STRAND = { hair: 22, bangs: 20 };          // 每根发丝的圈数，每圈 3 个点

// 当前点：坐标、离中线距离 ax、左右符号 s、骨骼权重（手臂、上臂、前臂、大腿、小腿、头、颈1、颈2）
let x = 0, y = 0, z = 0, ax = 0, s = 1, arm = 0, ua = 0, la = 0, th = 0, ca = 0, hd = 0, n1 = 0, n2 = 0, ox = 0, oy = 0, oz = 0;
let axis = {};                                         // 四肢骨骼轴线，createShaper 里填
const eyeR = () => Math.hypot((x - s * EX) / 1.25, z - EZ), eyeIn = () => ss(0.030, 0.0165, eyeR()) * ss(-0.035, -0.055, y), eyeNear = () => ss(0.042, 0.018, eyeR()) * ss(-0.03, -0.055, y) * ss(0.002, 0.012, ax);
const skinF = () => 1 - Math.min(1, n1 + n2), chinLow = () => ss(1.535, 1.556, z);
function radial(name, k) {                             // 围绕骨骼轴缩放截面
  const a = axis[name + (s > 0 ? '_l' : '_r')], px = x - a.p[0], py = y - a.p[1], pz = z - a.p[2], d = px * a.d[0] + py * a.d[1] + pz * a.d[2];
  ox += (px - a.d[0] * d) * k; oy += (py - a.d[1] * d) * k; oz += (pz - a.d[2] * d) * k; return d / a.l;
}
const along = name => { const a = axis[name + (s > 0 ? '_l' : '_r')]; return ((x - a.p[0]) * a.d[0] + (y - a.p[1]) * a.d[1] + (z - a.p[2]) * a.d[2]) / a.l; };

// key、分组、名称、两端含义、作用高度、作用部件、变形场（参数 = 1 时的位移，累加到 ox oy oz）
export const PARAMS = [
  // ---- 身材
  { key: 'head', tab: 'body', name: '头部大小', ends: ['小', '大'], z: [1.45, 9], on: FACE | HAIR | CLOTH, f() { const k = 0.09 * (hd + 0.5 * n2); ox += (x - HC[0]) * k; oy += (y - HC[1]) * k; oz += (z - HC[2]) * k; } },
  { key: 'neck', tab: 'body', name: '脖子长短', ends: ['短', '长'], z: [1.45, 9], on: FACE | HAIR | CLOTH, f() { oz += 0.020 * (hd + 0.7 * n2 + 0.15 * n1); } },
  { key: 'shoulder', tab: 'body', name: '肩宽', ends: ['窄', '宽'], z: [0, 1.6], on: ALL, f() { ox += s * 0.016 * (arm + (1 - arm) * ss(0.045, 0.13, ax) * ss(1.20, 1.40, z) * ss(1.60, 1.52, z)); } },
  { key: 'arm', tab: 'body', name: '手臂粗细', ends: ['细', '粗'], z: [0, 1.6], on: FACE | CLOTH, f() { if (ua > 0.01) radial('upperarm', 0.16 * ua * ss(0.05, 0.35, along('upperarm'))); if (la > 0.01) radial('lowerarm', 0.15 * la * ss(1.02, 0.80, along('lowerarm'))); } },
  { key: 'chest', tab: 'body', name: '胸围', ends: ['小', '大'], z: [1.12, 1.52], on: ALL, f() { oy -= 0.015 * bell(z, 1.325, 0.060) * (1 - arm) * ss(0, -0.08, y) * bell(ax, 0, 0.12); } },
  { key: 'torso', tab: 'body', name: '上身长短', ends: ['短', '长'], z: [0, 9], on: ALL, f() { const t = Math.min(1, Math.max(0, (z - 1.13) / 0.23)); oz += 0.030 * (arm + (1 - arm) * t); } },
  { key: 'waist', tab: 'body', name: '腰围', ends: ['细', '粗'], z: [0.98, 1.48], on: ALL, f() { const g = bell(z, 1.19, z > 1.19 ? 0.070 : 0.052) * (1 - arm); ox += x * 0.15 * g; oy += (y + 0.022) * 0.13 * g; } },
  { key: 'hip', tab: 'body', name: '胯宽', ends: ['窄', '宽'], z: [0.50, 1.25], on: ALL, f() { const g = bell(z, 0.99, z > 0.99 ? 0.070 : 0.185) * (1 - arm); ox += x * 0.11 * g; oy += y * 0.06 * g; } },
  { key: 'leg', tab: 'body', name: '腿长', ends: ['短', '长'], z: [0.1, 9], on: ALL, f() { oz += 0.075 * (arm + (1 - arm) * Math.min(1, Math.max(0, (z - 0.10) / 0.892))); } },
  { key: 'thigh', tab: 'body', name: '大腿粗细', ends: ['细', '粗'], z: [0.3, 1.05], on: FACE | CLOTH | SOCK, f() { if (th > 0.01) { const w = th * ss(1.02, 0.86, z); radial('thigh', 0.13 * w); ox += s * 0.008 * w; } } },
  { key: 'calf', tab: 'body', name: '小腿粗细', ends: ['细', '粗'], z: [0.05, 0.75], on: FACE | SOCK, f() { if (ca > 0.01) radial('calf', 0.15 * ca * ss(0.09, 0.20, z)); } },
  // ---- 脸型
  { key: 'faceW', tab: 'face', name: '脸宽', ends: ['窄', '宽'], z: [1.53, 1.74], on: FACE, f() { const w = eyeNear(), m = ss(0.045, -0.03, y) * ss(1.535, 1.585, z) * ss(1.735, 1.69, z) * skinF(); ox += (x * (1 - w) + s * EX * w) * 0.11 * m; } },
  { key: 'faceL', tab: 'face', name: '脸长', ends: ['短', '长'], z: [1.53, 1.665], on: FACE, f() { oz -= 0.010 * Math.min(1, Math.max(0, (1.660 - z) / 0.086)) * ss(0.005, -0.045, y) * skinF() * chinLow(); } },
  { key: 'cheek', tab: 'face', name: '脸颊肉', ends: ['瘦', '圆'], neg: 0.65, z: [1.55, 1.69], on: FACE, f() { const g = bell(ax, 0.050, 0.025) * bell(z, 1.625, 0.029) * ss(0.005, -0.045, y) * skinF(); ox += s * 0.0062 * g; oy -= 0.0058 * g; } },
  { key: 'bone', tab: 'face', name: '颧骨', ends: ['平', '高'], z: [1.61, 1.69], on: FACE, f() { const g = bell(ax, 0.058, 0.016) * bell(z, 1.650, 0.014) * ss(0, -0.035, y) * (1 - eyeIn()); ox += s * 0.0050 * g; oy -= 0.0030 * g; } },
  { key: 'jaw', tab: 'face', name: '下颌宽', ends: ['窄', '宽'], z: [1.535, 1.645], on: FACE, f() { ox += x * 0.13 * ss(0.018, 0.045, ax) * ss(0.03, -0.025, y) * ss(1.645, 1.598, z) * ss(1.535, 1.565, z) * (1 - 0.7 * Math.min(1, n1 + n2)); } },
  { key: 'chinL', tab: 'face', name: '下巴长短', ends: ['短', '长'], z: [1.535, 1.596], on: FACE, f() { oz -= 0.0095 * ss(1.596, 1.572, z) * chinLow() * ss(-0.02, -0.06, y) * skinF(); } },
  { key: 'chinW', tab: 'face', name: '下巴形状', ends: ['尖', '方'], z: [1.535, 1.63], on: FACE, f() { ox += x * 0.28 * bell(z, 1.572, 0.018) * ss(-0.03, -0.07, y) * skinF(); } },
  { key: 'chinF', tab: 'face', name: '下巴前后', ends: ['收', '翘'], z: [1.535, 1.62], on: FACE, f() { oy -= 0.0060 * bell(z, 1.574, 0.016) * bell(ax, 0, 0.022) * ss(-0.03, -0.07, y) * skinF(); } },
  { key: 'brain', tab: 'face', name: '额头', ends: ['平', '饱满'], z: [1.66, 1.79], on: FACE | HAIR, f() { oy -= 0.0060 * bell(z, 1.722, 0.022) * ss(-0.02, -0.07, y) * bell(ax, 0, 0.045); } },
  // ---- 五官
  { key: 'eyeS', tab: 'feat', name: '眼睛大小', ends: ['小', '大'], z: [1.62, 1.72], on: FACE, f() { const k = 0.15 * eyeIn(); ox += (x - s * EX) * k; oy += (y - EY) * k; oz += (z - EZ) * k; } },
  { key: 'eyeO', tab: 'feat', name: '眼睛开合', ends: ['眯', '睁'], lid: true },
  { key: 'eyeD', tab: 'feat', name: '眼距', ends: ['近', '远'], z: [1.62, 1.72], on: FACE, f() { ox += s * 0.0045 * eyeNear(); } },
  { key: 'eyeY', tab: 'feat', name: '眼睛高低', ends: ['低', '高'], z: [1.62, 1.72], on: FACE, f() { oz += 0.0055 * eyeNear(); } },
  { key: 'eyeT', tab: 'feat', name: '眼角', ends: ['下垂', '上扬'], z: [1.62, 1.72], on: FACE, f() { const k = 0.13 * eyeIn(), dx = x - s * EX, dz = z - EZ; oz += s * dx * k; ox -= s * dz * k; } },
  { key: 'browY', tab: 'feat', name: '眉毛高低', ends: ['低', '高'], z: [1.675, 1.73], on: FACE, f() { oz += 0.0050 * ss(1.676, 1.690, z) * ss(1.728, 1.702, z) * ss(0.070, 0.058, ax) * ss(-0.03, -0.055, y); } },
  { key: 'browT', tab: 'feat', name: '眉形', ends: ['下垂', '上挑'], z: [1.675, 1.73], on: FACE, f() { oz += 0.0042 * (ax - 0.034) / 0.022 * ss(1.676, 1.690, z) * ss(1.728, 1.702, z) * ss(0.070, 0.058, ax) * ss(-0.03, -0.055, y); } },
  { key: 'noseH', tab: 'feat', name: '鼻梁', ends: ['低', '高'], z: [1.615, 1.695], on: FACE | HAIR, f() { oy -= 0.0075 * bell(ax, 0, 0.011) * ss(1.620, 1.634, z) * ss(1.692, 1.655, z) * ss(-0.075, -0.098, y); } },
  { key: 'noseW', tab: 'feat', name: '鼻翼宽', ends: ['窄', '宽'], z: [1.60, 1.67], on: FACE, f() { ox += x * 0.27 * bell(z, 1.634, 0.014) * ss(-0.080, -0.098, y) * ss(0.034, 0.018, ax); } },
  { key: 'noseL', tab: 'feat', name: '鼻子长短', ends: ['短', '长'], z: [1.60, 1.68], on: FACE, f() { oz -= 0.0048 * bell(z, 1.634, 0.019) * ss(0.030, 0.012, ax) * ss(-0.078, -0.098, y); } },
  { key: 'noseT', tab: 'feat', name: '鼻尖', ends: ['下垂', '上翘'], z: [1.61, 1.67], on: FACE, f() { oz += 0.0042 * bell(z, 1.638, 0.011) * bell(ax, 0, 0.012) * ss(-0.100, -0.113, y); } },
  { key: 'mouthW', tab: 'feat', name: '嘴宽', ends: ['小', '大'], z: [1.56, 1.64], on: FACE, f() { ox += x * 0.22 * bell(z, MZ, 0.013) * ss(0.044, 0.024, ax) * ss(-0.06, -0.085, y); } },
  { key: 'lip', tab: 'feat', name: '嘴唇厚薄', ends: ['薄', '厚'], z: [1.56, 1.64], on: FACE, f() { const f = ss(-0.07, -0.09, y); oz += (z - MZ) * 0.50 * bell(z, MZ, 0.0105) * bell(ax, 0, 0.022) * f; oy -= 0.0020 * bell(z, MZ, 0.010) * bell(ax, 0, 0.018) * f; } },
  { key: 'smile', tab: 'feat', name: '嘴角', ends: ['下垂', '上扬'], neg: 0.75, z: [1.57, 1.65], on: FACE, f() { oz += ss(-0.06, -0.085, y) * (0.0036 * bell(ax, 0.0235, 0.011) * bell(z, 1.604, 0.012) + 0.0014 * bell(ax, 0.032, 0.013) * bell(z, 1.611, 0.015)); } },
  { key: 'mouthY', tab: 'feat', name: '嘴巴高低', ends: ['低', '高'], z: [1.55, 1.65], on: FACE, f() { oz += 0.0050 * bell(z, MZ, 0.014) * ss(0.045, 0.026, ax) * ss(-0.06, -0.085, y); } },
  // ---- 头发和尾巴（不走空间场，按发丝处理）
  { key: 'dense', tab: 'hair', name: '发量', ends: ['少', '多'], strand: true },
  { key: 'puff', tab: 'hair', name: '蓬松度', ends: ['贴头', '蓬松'], strand: true },
  { key: 'len', tab: 'hair', name: '头发长度', ends: ['短', '长'], strand: true },
  { key: 'bang', tab: 'hair', name: '刘海长度', ends: ['短', '长'], strand: true },
  { key: 'tailL', tab: 'hair', name: '尾巴长度', ends: ['短', '长'], tail: true },
  { key: 'tailF', tab: 'hair', name: '尾巴粗细', ends: ['细', '粗'], tail: true },
];
export const KEYS = PARAMS.map(p => p.key);
const BY = Object.fromEntries(PARAMS.map(p => [p.key, p])), FIELD = PARAMS.filter(p => p.f);
export const defaults = () => Object.fromEntries(KEYS.map(k => [k, 0]));

const ARM = /^(upperarm|lowerarm|hand|thumb|index|middle|ring|pinky)/;
export function createShaper(parts, rig) {
  // parts: [{ name, pos: Float32Array(米), nrm, idx, si, sw }]，结果写进 part.out / part.outN
  const N = rig.names, id = Object.fromEntries(N.map((n, i) => [n, i])), cls = N.map(n => ({
    arm: +ARM.test(n), ua: +/^upperarm/.test(n), la: +/^lowerarm/.test(n), th: +/^thigh/.test(n), ca: +/^calf/.test(n), hd: +/^(head|eye|lid)/.test(n), n1: +(n === 'neck_01'), n2: +(n === 'neck_02') }));
  for (const [a, b] of [['upperarm', 'lowerarm'], ['lowerarm', 'hand'], ['thigh', 'calf'], ['calf', 'foot']]) for (const g of ['_l', '_r']) {
    const p = rig.J[id[a + g]], q = rig.J[id[b + g]], d = q.map((v, i) => v - p[i]), l = Math.hypot(...d); axis[a + g] = { p, d: d.map(v => v / l), l };
  }
  const W = ['arm', 'ua', 'la', 'th', 'ca', 'hd', 'n1', 'n2'];
  const tb = rig.J[id.tail_00], td = (() => { const a = rig.J[id.tail_00], b = rig.J[id.tail_11], d = b.map((v, i) => v - a[i]), l = Math.hypot(...d); return d.map(v => v / l); })();
  const hash = i => { const v = Math.sin(i * 12.9898 + 4.1414) * 43758.5453; return v - Math.floor(v); };
  let strandBase = 0;
  for (const p of parts) {
    p.kind = KIND[p.name] ?? CLOTH; p.n = p.pos.length / 3; p.out ??= new Float32Array(p.pos.length);
    const K = STRAND[p.name];
    if (K) {                                            // 发丝：取每圈中心和三个点的偏移
      const rings = p.n / 3, C = p.C = new Float32Array(rings * 3), O = p.O = new Float32Array(p.n * 3); p.K = K; p.S = rings / K;
      for (let r = 0; r < rings; r++) for (let c = 0; c < 3; c++) { const a = p.pos[r * 9 + c], b = p.pos[r * 9 + 3 + c], e = p.pos[r * 9 + 6 + c], m = (a + b + e) / 3; C[r * 3 + c] = m; O[r * 9 + c] = a - m; O[r * 9 + 3 + c] = b - m; O[r * 9 + 6 + c] = e - m; }
      p.hdw = new Float32Array(rings); p.rnd = new Float32Array(p.S); p.front = new Uint8Array(p.S); p.cen = new Float32Array(C); p.swRest = p.sw.slice(); p.siRest = p.si.slice();
      for (let i = 0; i < p.S; i++) { p.rnd[i] = hash(strandBase + i); let f = 0; for (let k = 0; k < 4; k++) { const v = (i * K + K - 1) * 12 + k; if (p.sw[v] > 0 && /^hair_f/.test(N[p.si[v]])) f = 1; } p.front[i] = f; if (!f && !p.snag) p.snag = new Uint8Array(p.S); if (!f && p.name === 'hair') for (let k = 0; k < K; k++) { const c = (i * K + k) * 3; if (Math.abs(C[c]) > 0.128 && C[c + 1] < 0.03 && C[c + 2] > 1.18 && C[c + 2] < 1.44) p.snag[i] = 1; } }
      p.snag ??= new Uint8Array(p.S); strandBase += p.S; const top = p.sw.reduce((a, b) => Math.max(a, b), 0); p.unit = top > 1 ? top : 1;
      p.base = p.cen; p.D = new Float32Array(C.length); p.w = null;
    } else { p.base = p.pos; p.D = new Float32Array(p.pos.length); }
    const m = p.base.length / 3; p.w = {};
    if (p.kind !== TAIL) {
      const tot = new Float32Array(m); for (const w of W) p.w[w] = new Float32Array(m);
      for (let i = 0; i < m; i++) { const v = K ? i * 3 : i; for (let k = 0; k < 4; k++) { const wt = p.sw[v * 4 + k]; if (!wt) continue; tot[i] += wt; const c = cls[p.si[v * 4 + k]]; for (const w of W) if (c[w]) p.w[w][i] += wt; } for (const w of W) p.w[w][i] /= tot[i] || 1; }
    }
    if (p.nrm && ['skin', 'shirt', 'skirt', 'stocking'].includes(p.name)) { p.g0 = faceNormals(p.pos, p.idx, new Float32Array(p.pos.length)); p.g1 = new Float32Array(p.pos.length); p.outN ??= new Float32Array(p.nrm); }
  }
  function faceNormals(P, I, o) {
    o.fill(0);
    for (let i = 0; i < I.length; i += 3) {
      const a = I[i] * 3, b = I[i + 1] * 3, c = I[i + 2] * 3, ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; for (const k of [a, b, c]) { o[k] += nx; o[k + 1] += ny; o[k + 2] += nz; }
    }
    for (let i = 0; i < o.length; i += 3) { const l = Math.hypot(o[i], o[i + 1], o[i + 2]) || 1; o[i] /= l; o[i + 1] /= l; o[i + 2] /= l; } return o;
  }
  // 把一组参数的场累加到 D（位移）上
  function addField(p, list, D) {
    const B = p.base, w = p.w, n = B.length / 3;
    for (const [q, v] of list) {
      if (!(q.on & p.kind)) continue; const z0 = q.z[0], z1 = q.z[1], f = q.f;
      for (let i = 0; i < n; i++) {
        z = B[i * 3 + 2]; if (z < z0 || z > z1) { if (!(w.arm[i] > 0 && (q.key === 'leg' || q.key === 'torso' || q.key === 'shoulder'))) continue; }
        x = B[i * 3]; y = B[i * 3 + 1]; s = x < 0 ? -1 : 1; ax = x * s; arm = w.arm[i]; ua = w.ua[i]; la = w.la[i]; th = w.th[i]; ca = w.ca[i]; hd = w.hd[i]; n1 = w.n1[i]; n2 = w.n2[i];
        ox = oy = oz = 0; f(); D[i * 3] += ox * v; D[i * 3 + 1] += oy * v; D[i * 3 + 2] += oz * v;
      }
    }
  }
  function at(P, w, kind, list) {                       // 单个点（骨骼、采样点）
    const d = [0, 0, 0]; [x, y, z] = P; s = x < 0 ? -1 : 1; ax = x * s; ({ arm = 0, ua = 0, la = 0, th = 0, ca = 0, hd = 0, n1 = 0, n2 = 0 } = w);
    for (const [q, v] of list) { if (!(q.on & kind)) continue; if ((z < q.z[0] || z > q.z[1]) && !arm) continue; ox = oy = oz = 0; q.f(); d[0] += ox * v; d[1] += oy * v; d[2] += oz * v; } return d;
  }
  const active = P => FIELD.filter(q => P[q.key]).map(q => [q, P[q.key] < 0 ? P[q.key] * (q.neg || 1) : P[q.key]]);
  let cacheKeys = '', last = null;
  const HB = ['bl', 'br', 'bc', 'fl', 'fr'].map(c => [0, 1, 2].map(i => id[`hair_${c}_${i}`]));
  function strandCenters(p, P) {                        // 剪短：沿原来的发丝走向截断；加长：发尾往下延伸
    const { C, K, S } = p, o = p.cen, bang = p.name === 'bangs', v = bang ? P.bang : P.len;
    if (!v) { o.set(C); return; }
    for (let i = 0; i < S; i++) {
      const b = i * K * 3, tip = C[b + (K - 1) * 3 + 2]; let u = K - 1;
      if (v < 0) {
        if (bang) u = (K - 1) * (1 + 0.38 * v);
        else { const avg = p.front[i] ? 1.225 : 1.105, cut = tip + (1.500 + (tip - avg) * 0.6 - tip) * -v; let k = K - 1; while (k > 4 && C[b + (k - 1) * 3 + 2] < cut) k--; const a = C[b + (k - 1) * 3 + 2], e = C[b + k * 3 + 2]; u = Math.max(4, k - 1 + Math.min(1, Math.max(0, (a - cut) / Math.max(1e-6, a - e)))); }
      }
      if (v > 0 && !bang) {                              // 加长：原来那段一点不动，只在发尾接着往下长，并往外让开裙子
        const e = 0.10 * v, rate = Math.max(1e-4, (C[b + (K - 2) * 3 + 2] - tip)), ex = Math.min(4, e / rate), f = p.front[i];
        for (let k = 0; k < K; k++) {
          const q = (K - 1 + ex) * k / (K - 1), j = Math.min(K - 2, Math.floor(q)), g = Math.min(1, q - j), d = q > K - 1 ? (q - K + 1) / ex * e : 0;
          for (let c = 0; c < 3; c++) o[b + k * 3 + c] = C[b + j * 3 + c] * (1 - g) + C[b + (j + 1) * 3 + c] * g;
          if (d) { o[b + k * 3 + 2] -= d; o[b + k * 3 + 1] += (f ? -0.032 : 0.012) * ss(0, 0.065, d); }
        }
        continue;
      }
      for (let k = 0; k < K; k++) {
        const t = k / (K - 1), q = u * t, j = Math.min(K - 2, Math.floor(q)), f = q - j;
        for (let c = 0; c < 3; c++) o[b + k * 3 + c] = C[b + (j) * 3 + c] * (1 - f) + C[b + (j + 1) * 3 + c] * f;
        if (v > 0) o[b + k * 3 + 2] -= v * 0.022 * t * t;
      }
    }
  }
  function hairWeights(p, P) {                          // 剪短以后按新高度重新分配头发骨骼
    if (!P.len || p.name !== 'hair') { if (p.reW) { p.sw.set(p.swRest); p.si.set(p.siRest); p.reW = false; return true; } return false; }
    const { K, S, cen } = p, U = p.unit; p.reW = true;
    for (let i = 0; i < S; i++) for (let k = 0; k < K; k++) {
      const r = i * K + k, X = cen[r * 3], Z = cen[r * 3 + 2], h = ss(1.487, 1.597, Z), a1 = ss(1.422, 1.302, Z), a2 = ss(1.292, 1.172, Z), lv = [1 - a1, a1 * (1 - a2), a1 * a2]; const l = [[id.head, h]];
      if (h < 1) { const F = p.front[i], bl = ss(0, 0.075, X), br = ss(0, -0.075, X); for (let e = 0; e < 3; e++) if (F) l.push([HB[X > 0 ? 3 : 4][e], (1 - h) * lv[e]]); else l.push([HB[0][e], (1 - h) * lv[e] * bl], [HB[1][e], (1 - h) * lv[e] * br], [HB[2][e], (1 - h) * lv[e] * (1 - bl - br)]); }
      l.sort((a, b) => b[1] - a[1]); l.length = Math.min(4, l.length); while (l.length < 4) l.push([0, 0]); const t = l.reduce((n, e) => n + e[1], 0);
      for (let m = 0; m < 3; m++) for (let e = 0; e < 4; e++) { p.si[(r * 3 + m) * 4 + e] = l[e][0]; p.sw[(r * 3 + m) * 4 + e] = U === 1 ? l[e][1] / t : Math.round(l[e][1] / t * U); }
    }
    return true;
  }
  // 脸变宽时头发整体往外让，不跟着脸颊的起伏弯；脸变窄时整体收一点
  const sk0 = parts.find(p => p.name === 'skin'), side = [], Z0 = 1.54, DZ = 0.01, NB = 20; let away = null;
  if (sk0) for (let b = 0; b < NB; b++) {
    const c = []; for (let i = 0; i < sk0.n; i++) { const X = sk0.pos[i * 3], Y = sk0.pos[i * 3 + 1], Z = sk0.pos[i * 3 + 2]; if (X > 0.03 && Y < 0.012 && Math.abs(Z - Z0 - b * DZ) < 0.004 && sk0.w.hd[i] > 0.4) c.push([X, Y, Z]); }
    const Q = []; for (const [lo, hi] of [[-0.02, 0.012], [-0.05, -0.02], [-0.08, -0.05]]) { const g = c.filter(q => q[1] >= lo && q[1] < hi).sort((a, b) => b[0] - a[0])[0]; if (g) Q.push(g); } side.push(Q);
  }
  // 眉毛贴着皮肤走：每个点跟最近的三个皮肤顶点一起移动，抬高时不会陷进去
  const brow = parts.find(p => p.name === 'brow');
  if (sk0 && brow) {
    const near = []; for (let i = 0; i < sk0.n; i++) { const a = i * 3; if (sk0.pos[a + 1] < -0.03 && sk0.pos[a + 2] > 1.66 && sk0.pos[a + 2] < 1.73) near.push(i); }
    const id3 = brow.bi = new Uint32Array(brow.n * 3), w3 = brow.bw = new Float32Array(brow.n * 3);
    for (let v = 0; v < brow.n; v++) {
      const b = [[9, 0], [9, 0], [9, 0]], X = brow.pos[v * 3], Y = brow.pos[v * 3 + 1], Z = brow.pos[v * 3 + 2];
      for (const i of near) { const d = (sk0.pos[i * 3] - X) ** 2 + (sk0.pos[i * 3 + 1] - Y) ** 2 + (sk0.pos[i * 3 + 2] - Z) ** 2; if (d < b[2][0]) { b[2] = [d, i]; b.sort((p, q) => p[0] - q[0]); } }
      const t = b.reduce((n, q) => n + 1 / (Math.sqrt(q[0]) + 1e-4), 0); b.forEach((q, k) => { id3[v * 3 + k] = q[1]; w3[v * 3 + k] = 1 / (Math.sqrt(q[0]) + 1e-4) / t; });
    }
  }
  const order = sk0 ? [sk0, ...parts.filter(p => p !== sk0)] : parts;
  function makeAway(act) {
    const A = act.filter(([q]) => q.tab === 'face'); away = null; if (!A.length) return; const o = new Float32Array(NB), E = side.map(Q => Q.length ? Math.max(...Q.map(q => at(q, { hd: 1 }, FACE, A)[0])) : 0);
    let m = 0; for (let b = NB - 1; b >= 0; b--) { m = Math.max(m, E[b]); o[b] = m; } const nar = Math.min(0, E[11]) * 0.8; for (let b = 0; b < NB; b++) o[b] = o[b] > 0.0004 ? o[b] : nar;
    away = z0 => { const u = Math.min(NB - 1.001, Math.max(0, (z0 - Z0) / DZ)), j = Math.floor(u), v = o[j] * (1 - u + j) + o[j + 1] * (u - j); return v * ss(1.40, 1.52, z0) * (v < 0 ? ss(1.730, 1.685, z0) : 1); };
    const raw = o.slice(); for (let n = 0; n < 6; n++) for (let b = 1; b < NB - 1; b++) o[b] = Math.max(raw[b] * (raw[b] > 0 ? 1 : 0), (o[b - 1] + o[b] * 2 + o[b + 1]) / 4);
  }
  function apply(P, { quick = false } = {}) {
    const prev = last, changed = prev ? KEYS.filter(k => (P[k] || 0) !== (prev[k] || 0)) : KEYS, act = active(P), key = changed.join();
    const lenDirty = !prev || changed.includes('len') || changed.includes('bang'), fieldDirty = !prev || changed.some(k => BY[k].f), strandDirty = fieldDirty || changed.some(k => BY[k].strand), tailDirty = fieldDirty || changed.some(k => BY[k].tail);
    const split = quick && !lenDirty, rest = split ? act.filter(([q]) => !changed.includes(q.key)) : [], live = split ? act.filter(([q]) => changed.includes(q.key)) : act, reuse = split && cacheKeys === key;
    makeAway(act); const list = act, tOff = tailDirty ? at(tb, {}, CLOTH, list) : null; let weightsDirty = false;
    for (const p of order) {
      if (p.kind === TAIL) {
        if (!tailDirty) { p.dirty = false; continue; } p.dirty = true; const kl = 0.35 * (P.tailL || 0), kf = 0.38 * (P.tailF || 0);
        for (let i = 0; i < p.n; i++) { const a = p.pos[i * 3] - tb[0], b = p.pos[i * 3 + 1] - tb[1], c = p.pos[i * 3 + 2] - tb[2], d = a * td[0] + b * td[1] + c * td[2], f = kf * ss(0.0, 0.06, d), l = d > 0 ? d * kl : 0;
          p.out[i * 3] = p.pos[i * 3] + tOff[0] + td[0] * l + (a - td[0] * d) * f; p.out[i * 3 + 1] = p.pos[i * 3 + 1] + tOff[1] + td[1] * l + (b - td[1] * d) * f; p.out[i * 3 + 2] = p.pos[i * 3 + 2] + tOff[2] + td[2] * l + (c - td[2] * d) * f; }
        continue;
      }
      if (p.K ? !(strandDirty || lenDirty) : !fieldDirty) { p.dirty = false; continue; } p.dirty = true;
      if (p.K && lenDirty) { strandCenters(p, P); weightsDirty = hairWeights(p, P) || weightsDirty; p.wDirty = true; if (p.name === 'hair') for (let r = 0; r < p.w.hd.length; r++) { let h = 0, t = 0; for (let k = 0; k < 4; k++) { const wt = p.sw[r * 12 + k]; t += wt; if (cls[p.si[r * 12 + k]].hd) h += wt; } p.w.hd[r] = h / (t || 1); } }
      const D = p.D;
      if (p.bi) { const S = sk0.D; for (let v = 0; v < p.n; v++) for (let c = 0; c < 3; c++) { let d = 0; for (let k = 0; k < 3; k++) d += S[p.bi[v * 3 + k] * 3 + c] * p.bw[v * 3 + k]; D[v * 3 + c] = d; } }
      else if (split) { p.B0 ??= new Float32Array(D.length); if (!reuse) { p.B0.fill(0); addField(p, rest, p.B0); } D.set(p.B0); addField(p, live, D); } else { D.fill(0); addField(p, act, D); }
      if (p.K) strands(p, P); else { const o = p.out, b = p.base; for (let i = 0; i < o.length; i++) o[i] = b[i] + D[i]; }
      if (p.g0) { faceNormals(p.out, p.idx, p.g1); const { g0, g1, nrm, outN } = p; for (let i = 0; i < outN.length; i += 3) { const a = nrm[i] + g1[i] - g0[i], b = nrm[i + 1] + g1[i + 1] - g0[i + 1], c = nrm[i + 2] + g1[i + 2] - g0[i + 2], l = Math.hypot(a, b, c) || 1; outN[i] = a / l; outN[i + 1] = b / l; outN[i + 2] = c / l; } }
    }
    cacheKeys = split ? key : ''; last = { ...P }; return { rig: rigFor(P, act), weightsDirty };
  }
  function strands(p, P) {
    const { K, S, cen, D, O, out, rnd } = p, bang = p.name === 'bangs', de = P.dense || 0, pu = P.puff || 0, wide = de >= 0 ? 1 + 0.55 * de : 1 + 0.15 * de, amp = (pu >= 0 ? 0.026 * pu : 0.007 * pu) * (bang ? 0.35 : 1) + (de > 0 ? 0.006 * de : 0) * (bang ? 0.3 : 1);
    const loose = !bang && (amp > 0 || P.len < 0);          // 剪短或蓬松时，搭在袖子上的几根不画，免得抬手时扎进袖子
    const tight = Math.min(1, 1.6 * (Math.max(0, P.arm || 0) + Math.max(0, P.hip || 0) + Math.max(0, -(P.shoulder || 0)) + Math.max(0, amp) * 60));
    for (let i = 0; i < S; i++) {
      const w = rnd[i] < -de * 0.62 || (loose && p.snag[i]) ? 0 : wide;
      for (let k = 0; k < K; k++) {
        const r = (i * K + k) * 3, t = k / (K - 1); let X = cen[r] + D[r], Y = cen[r + 1] + D[r + 1], Zz = cen[r + 2] + D[r + 2];
        if (away) { const a = Math.abs(cen[r]); const m = away(cen[r + 2]); X += Math.sign(cen[r]) * m * (m > 0 ? ss(0.028, 0.060, a) : ss(0.068, 0.086, a)) * ss(0.075, 0.0, cen[r + 1]);   // 往外让时两侧都动，往里收只收外层长发
          }
        if (tight && !bang && !p.front[i]) X -= Math.sign(cen[r]) * 0.010 * tight * ss(0.085, 0.120, Math.abs(cen[r])) * ss(1.20, 1.08, cen[r + 2]);   // 手臂贴近身体时，背后两侧的发尾往中间收
        if (amp) { const up = ss(1.46, 1.58, cen[r + 2]), a = cen[r] * (up - 0.08 * (1 - up)), b = (cen[r + 1] - 0.004) * up + (1 - up) * (amp < 0 ? 0 : p.front[i] ? -0.10 : 0.10), c = Math.max(0, cen[r + 2] - 1.70) * 1.3,   // 肩以上往四周蓬，肩以下只往前后蓬，不挤进手臂
          l = Math.hypot(a, b, c) || 1, e = amp * ss(0, 0.20, t) * (1 - 0.45 * ss(0.55, 1, t)) * (amp < 0 ? up : 1) / l; X += a * e; Y += b * e; Zz += c * e;
          if (amp > 0 && p.front[i]) Y -= Math.min(1, amp / 0.008) * 0.016 * ss(0.095, 0.125, Math.abs(cen[r])) * ss(1.44, 1.35, cen[r + 2]); }   // 夹在衣身和袖子之间的几根往前让
        for (let m = 0; m < 3; m++) { const q = r * 3 + m * 3; out[q] = X + O[q] * w; out[q + 1] = Y + O[q + 1] * w; out[q + 2] = Zz + O[q + 2] * w; }
      }
    }
  }
  const add = (a, d) => a.map((v, i) => v + d[i]);
  function rigFor(P, act = active(P)) {
    const tOff = at(tb, {}, CLOTH, act), kl = 0.35 * (P.tailL || 0);
    const J = rig.J.map((j, i) => { const n = N[i]; if (/^tail/.test(n)) { const d = (j[0] - tb[0]) * td[0] + (j[1] - tb[1]) * td[1] + (j[2] - tb[2]) * td[2]; return j.map((v, k) => v + tOff[k] + td[k] * d * kl); } return add(j, at(j, cls[i], /^skirt/.test(n) ? CLOTH : /^hair/.test(n) ? HAIR : FACE, act)); });
    const legs = act.filter(([q]) => q.on & (FACE | CLOTH));
    const thighSamples = rig.thighSamples.map(t => { const w = {}; t.b.forEach((b, k) => { for (const c of W) if (cls[b][c]) w[c] = (w[c] || 0) + t.w[k]; }); return { p: add(t.p, at(t.p, w, FACE, legs)), b: t.b, w: t.w }; });
    const armUp = i => at(rig.J[id[i]], { arm: 1 }, FACE, act), hipP = [0.165, 0.030, 1.060];
    return { ...rig, J, thighSamples, skirtEnd: rig.skirtEnd.map(e => add(e, at(e, {}, CLOTH, act))), ik: { hip: add(at(hipP, {}, CLOTH, act), [0.012 * Math.max(0, P.hip || 0), 0, 0]), wave: armUp('upperarm_r') },
      abd: Math.max(0, 2.6 * (P.hip || 0)) + Math.max(0, -2.2 * (P.shoulder || 0)) + Math.max(0, 1.2 * (P.arm || 0)) + Math.max(0, 1.0 * (P.thigh || 0)) + Math.max(0, 2.0 * (P.torso || 0)), lidBias: -(P.eyeO || 0) * ((P.eyeO || 0) > 0 ? 0.13 : 0.32) };
  }
  // 某个顶点对参数的响应（参数 +1 时的位移），给拖动点用
  function response(p, i, key, P) {
    const q = BY[key], K = p.K, v = K ? Math.floor(i / 3) : i, B = p.base, pt = [B[v * 3], B[v * 3 + 1], B[v * 3 + 2]], h = 0.5;
    if (q.f) { const w = {}; for (const c of W) w[c] = p.w[c] ? p.w[c][v] : 0; return at(pt, w, p.kind === TAIL ? CLOTH : p.kind, [[q, 1]]); }
    if (key === 'puff') { const l = Math.hypot(pt[0], pt[1]) || 1; return [0.026 * pt[0] / l, 0.026 * pt[1] / l, 0]; }
    if (key === 'dense') return [0.012 * Math.sign(pt[0]), 0, 0]; if (key === 'len') return [0, 0, -0.34]; if (key === 'bang') return [0, 0, -0.035];
    if (key === 'tailL') { const d = (pt[0] - tb[0]) * td[0] + (pt[1] - tb[1]) * td[1] + (pt[2] - tb[2]) * td[2]; return td.map(t => t * d * 0.35); } if (key === 'tailF') return [0.01, 0, 0]; return [0, 0, h];
  }
  return { parts, apply, response, id };
}

// ---------- 模型上的拖动点：贴在哪、改哪几个参数 ----------
export const HANDLES = [
  { tab: 'body', name: '肩', at: [0.150, 0.02, 1.455], on: 'shirt', keys: ['shoulder', 'torso'], both: true }, { tab: 'body', name: '胸', at: [0.055, -0.14, 1.325], on: 'shirt', keys: ['chest'], both: true },
  { tab: 'body', name: '腰', at: [0.105, -0.02, 1.185], on: 'shirt', keys: ['waist'], both: true }, { tab: 'body', name: '胯', at: [0.155, -0.02, 1.00], on: 'skirt', keys: ['hip', 'leg'], both: true },
  { tab: 'body', name: '大腿', at: [0.150, -0.02, 0.78], on: 'skin', keys: ['thigh'], both: true }, { tab: 'body', name: '膝', at: [0.10, -0.07, 0.53], on: 'stocking', keys: ['leg'], both: true },
  { tab: 'body', name: '小腿', at: [0.152, 0.0, 0.36], on: 'stocking', keys: ['calf'], both: true }, { tab: 'body', name: '前臂', at: [0.345, -0.02, 1.20], on: 'skin', keys: ['arm'], both: true }, { tab: 'body', name: '脖子', at: [0, -0.035, 1.545], on: 'skin', keys: ['neck', 'head'] },
  { tab: 'face', name: '脸颊', at: [0.050, -0.08, 1.618], on: 'skin', keys: ['cheek', 'faceL'], both: true }, { tab: 'face', name: '颧骨', at: [0.062, -0.06, 1.650], on: 'skin', keys: ['bone', 'faceW'], both: true }, { tab: 'face', name: '下颌', at: [0.050, -0.045, 1.590], on: 'skin', keys: ['jaw'], both: true },
  { tab: 'face', name: '下巴', at: [0, -0.10, 1.572], on: 'skin', keys: ['chinL', 'chinF'] }, { tab: 'face', name: '下巴两侧', at: [0.022, -0.09, 1.570], on: 'skin', keys: ['chinW'], both: true }, { tab: 'face', name: '额头', at: [0, -0.10, 1.715], on: 'skin', keys: ['brain'] },
  { tab: 'feat', name: '眼尾', at: [0.0475, -0.085, 1.672], on: 'skin', keys: ['eyeS', 'eyeT'], both: true }, { tab: 'feat', name: '眼头', at: [0.0135, -0.092, 1.668], on: 'skin', keys: ['eyeD', 'eyeY'], both: true }, { tab: 'feat', name: '眉尾', at: [0.055, -0.08, 1.690], on: 'skin', keys: ['browT'], both: true }, { tab: 'feat', name: '眉头', at: [0.018, -0.10, 1.692], on: 'skin', keys: ['browY'], both: true },
  { tab: 'feat', name: '鼻尖', at: [0, -0.119, 1.638], on: 'skin', keys: ['noseL', 'noseH'] }, { tab: 'feat', name: '鼻翼', at: [0.0155, -0.104, 1.633], on: 'skin', keys: ['noseW'], both: true }, { tab: 'feat', name: '嘴角', at: [0.0215, -0.0915, 1.603], on: 'skin', keys: ['mouthW', 'smile'], both: true }, { tab: 'feat', name: '下唇', at: [0, -0.107, 1.594], on: 'skin', keys: ['lip'] },
  { tab: 'hair', name: '蓬松', at: [0.115, -0.02, 1.60], on: 'hair', keys: ['puff'], both: true }, { tab: 'hair', name: '发尾', at: [0.120, -0.09, 1.235], on: 'hair', keys: ['len'], both: true, tip: true }, { tab: 'hair', name: '刘海', at: [0.0, -0.11, 1.695], on: 'bangs', keys: ['bang'], tip: true }, { tab: 'hair', name: '尾尖', at: [0, 0.50, 0.58], on: 'tail', keys: ['tailL'] },
];
// ---------- 预设 ----------
export const PRESETS = {
  body: [['默认', {}], ['模特', { leg: 0.55, waist: -0.45, hip: -0.15, head: -0.45, neck: 0.4, arm: -0.35, thigh: -0.35, calf: -0.3, shoulder: 0.15 }], ['匀称', { waist: -0.2, hip: 0.35, thigh: 0.25, calf: 0.15, chest: 0.2, leg: 0.1 }], ['娇小', { leg: -0.6, torso: -0.4, shoulder: -0.55, head: 0.5, arm: -0.2, neck: -0.2 }]],
  face: [['默认', {}], ['圆脸', { faceW: 0.3, faceL: -0.5, cheek: 0.6, jaw: 0.1, chinL: -0.35, chinW: 0.1 }], ['鹅蛋脸', { faceW: -0.05, faceL: 0.15, cheek: 0.25, jaw: -0.2, chinL: 0.15, chinW: 0 }], ['小V脸', { faceW: -0.25, faceL: -0.25, cheek: 0.05, jaw: -0.65, chinL: 0.1, chinW: -0.45 }]],
  feat: [['默认', {}], ['甜美', { eyeS: 0.6, eyeO: 0.6, eyeY: -0.35, noseL: -0.5, noseW: -0.2, mouthW: -0.3, lip: 0.3, smile: 0.35 }], ['猫系', { eyeS: 0.3, eyeT: 0.75, eyeO: 0.2, browT: 0.5, noseW: -0.35, noseT: 0.3, smile: 0.4 }], ['清冷', { eyeO: -0.25, eyeT: 0.25, browY: -0.25, noseH: 0.45, noseW: -0.35, lip: -0.35, smile: -0.1 }]],
  hair: [['默认', {}], ['浓密', { dense: 0.85, puff: 0.45, bang: 0.1 }], ['中长', { len: -0.5, dense: 0.35, puff: 0.3 }], ['短发', { len: -0.95, dense: 0.4, puff: 0.35, bang: -0.1 }]],
};
