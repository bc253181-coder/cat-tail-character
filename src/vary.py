# 变形结果写回 npz，目录结构和 fin 一样，check.py 直接能读
import numpy as np,json,sys,os
L=json.load(open('build/raw/list.json')); J0=json.load(open('build/fin/J3.json')); NB=None; Z={f:dict(np.load(f'build/fin/{f}.npz')) for f in ('p_body','p_body2','p_cloth2','p_hair')}
for name in sys.argv[1:]:
    D=f'build/var/{name}/'; r=json.load(open(D+'rig.json')); O={f:dict(z) for f,z in Z.items()}
    for l in L:
        k=l['part']; o=O[l['file']]; o[k+'|co']=np.fromfile(D+l['n']+'.co','<f4').reshape(-1,3).astype(float)
        if os.path.exists(D+l['n']+'.si'):
            si=np.fromfile(D+l['n']+'.si','u1').reshape(-1,4); sw=np.fromfile(D+l['n']+'.sw','<f4').reshape(-1,4); W=np.zeros(o[k+'|W'].shape,'f4'); np.add.at(W,(np.arange(len(W))[:,None],si),sw); o[k+'|W']=W
        os.remove(D+l['n']+'.co')
    for f,o in O.items(): np.savez(D+f+'.npz',**o)
    J=dict(J0); J.update({n:p for n,p in zip(r['names'],r['J'])}); J['_prop']=[*J0['_prop'][:2],r['J'][r['names'].index('pelvis')][2]-0.98237]; json.dump(J,open(D+'J3.json','w'))
