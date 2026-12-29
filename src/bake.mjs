// 用网页同一份动画代码逐帧跑，输出每帧每根骨的全局矩阵（旋转 9 + 平移 3），供 Blender 检查
import fs from 'fs'; import {pathToFileURL} from 'url'; import * as A from '../docs/anim.js';
const THREE=await import(process.env.THREE_MODULE ? pathToFileURL(process.env.THREE_MODULE).href : 'three');
export { THREE };
export function bake(rig, less = 1) { const out={}, fps=60;
const runs={idle:['idle',7.5,10],walk:['walk',A.WALK.period*3,16,A.WALK.period],hip:['hip',8,8],wave:['wave',4,10],walkfast:['walk',A.WALK.period*2,8,A.WALK.period,{speed:1.4,tail:1.8}],blend:['mix',2.4,14]};
for(const [k,[act,T,n0,from=0,opt={}]] of Object.entries(runs)){ const n=Math.max(3,Math.round(n0*less));
  const an=A.createAnimator(THREE,rig), F=[]; const steps=Math.round(T*fps/(opt.speed||1)), start=Math.round(from*fps/(opt.speed||1)); const pick=new Set(Array.from({length:n},(_,i)=>Math.round(start+(steps-1-start)*i/(n-1))));
  for(let i=0;i<steps;i++){ const t=i/fps; let w={[act]:1};
    if(act==='mix'){ const seq=['idle','walk','hip','wave','idle'],s=t/.6,j=Math.min(3,Math.floor(s)),f=Math.min(1,(s-j)); const e=f*f*(3-2*f); w={}; w[seq[j]]=(w[seq[j]]||0)+1-e; w[seq[j+1]]=(w[seq[j+1]]||0)+e; }
    an.update(t,1/fps,w,opt); if(!pick.has(i)) continue;
    const m=new THREE.Matrix4(); F.push(rig.names.map((_,b)=>{ m.makeRotationFromQuaternion(an.gq[b]); const e=m.elements,J=an.joint[b],p=an.gp[b]; const R=[e[0],e[4],e[8],e[1],e[5],e[9],e[2],e[6],e[10]]; const q=[0,1,2].map(r=>p.getComponent(r)-(R[3*r]*J.x+R[3*r+1]*J.y+R[3*r+2]*J.z)); return [...R,...q].map(x=>+x.toFixed(6)); })); }
  out[k]=F; }
return out; }
if (process.argv[1].endsWith('bake.mjs')) { const out=bake(JSON.parse(fs.readFileSync('build/rig.json'))); fs.writeFileSync('build/poses.json',JSON.stringify(out)); console.log(Object.entries(out).map(([k,v])=>k+':'+v.length).join(' ')); }
