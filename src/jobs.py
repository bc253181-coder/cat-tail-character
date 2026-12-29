# 自检用的参数组合：单项拉满、整组拉满、预设、随机
import json,random,re,subprocess
K=json.loads(subprocess.run(['node','--input-type=module','-e',"import {PARAMS,PRESETS} from './docs/shape.js';console.log(JSON.stringify({p:PARAMS.map(p=>[p.key,p.tab]),s:PRESETS}))"],capture_output=True,text=True,encoding='utf8').stdout)
body=[k for k,t in K['p'] if t=='body']; face=[k for k,t in K['p'] if t in('face','feat')]; hair=[k for k,t in K['p'] if t=='hair']; r=random.Random(5)
A={'zero':{}}
for k in body: A[k+'_P']={k:1}; A[k+'_N']={k:-1}
A['allP']={k:1 for k in body}; A['allN']={k:-1 for k in body}
B={}
for k in hair: B[k+'_P']={k:1}; B[k+'_N']={k:-1}
B['faceP']={k:1 for k in face}; B['faceN']={k:-1 for k in face}
for t in ('body','hair'):
    for i,(n,p) in enumerate(K['s'][t][1:]): B[f'set_{t}{i}']=p
for i in range(8): B[f'rnd{i}']={k:round(r.uniform(-1,1),2) for k in body+face+hair}
json.dump(A,open('build/jA.json','w')); json.dump(B,open('build/jB.json','w')); print(len(A),len(B))
