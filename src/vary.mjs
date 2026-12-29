// 把若干组捏人参数套到模型上，输出变形后的网格、骨骼和动画姿势，供 check.py 检查。node src/vary.mjs 名字=参数JSON …（或 @文件）
import fs from 'fs'; import { bake } from './bake.mjs'; import { createShaper, defaults } from '../docs/shape.js';
const list = JSON.parse(fs.readFileSync('build/raw/list.json')), rig = JSON.parse(fs.readFileSync('build/rig.json')), rd = (n, e, T) => { const b = fs.readFileSync(`build/raw/${n}.${e}`); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
const parts = list.map(l => ({ name: l.part, tag: l.n, pos: rd(l.n, 'co', Float32Array), idx: rd(l.n, 'tri', Uint32Array), si: rd(l.n, 'si', Uint8Array), sw: rd(l.n, 'sw', Float32Array) }));
const sh = createShaper(parts, rig), jobs = JSON.parse(fs.readFileSync(process.argv[2])), less = +(process.argv[3] || 0.45);
for (const [name, P] of Object.entries(jobs)) {
  const t = performance.now(), r = sh.apply({ ...defaults(), ...P }), dt = performance.now() - t, D = `build/var/${name}`; fs.mkdirSync(D, { recursive: true });
  for (const p of parts) { fs.writeFileSync(`${D}/${p.tag}.co`, p.out); if (p.K) { fs.writeFileSync(`${D}/${p.tag}.si`, p.si); fs.writeFileSync(`${D}/${p.tag}.sw`, p.sw); } }
  fs.writeFileSync(`${D}/rig.json`, JSON.stringify(r.rig)); fs.writeFileSync(`${D}/poses.json`, JSON.stringify(bake(r.rig, less))); console.log(name, dt.toFixed(0) + 'ms');
}
