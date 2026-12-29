# fin/*.npz -> raw/：给 node 用的平铺数组（完整皮肤另存为 skinfull）
import numpy as np,json,os
os.makedirs('build/raw',exist_ok=True); L=[]
for f in ('p_body','p_body2','p_cloth2','p_hair'):
    z=np.load(f'build/fin/{f}.npz')
    for k in sorted({x.split('|')[0] for x in z.files}):
        if f=='p_body' and k!='skin': continue
        n='skinfull' if f=='p_body' else k; W=z[k+'|W']; o=np.argsort(-W,axis=1)[:,:4]; w=np.take_along_axis(W,o,1); w=w/w.sum(1,keepdims=True)
        z[k+'|co'].astype('<f4').tofile(f'build/raw/{n}.co'); z[k+'|tri'].astype('<u4').tofile(f'build/raw/{n}.tri'); o.astype('u1').tofile(f'build/raw/{n}.si'); w.astype('<f4').tofile(f'build/raw/{n}.sw'); L.append(dict(n=n,part=k,file=f))
json.dump(L,open('build/raw/list.json','w')); print('raw',len(L))
