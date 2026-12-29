# 阶段5：拉长腿。脚踝以上到胯之间按比例拉长，胯以上（含手臂、尾巴、头发）整体上移；网格和骨骼同一套映射
import sys,os,json,shutil; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
O=sys.argv[sys.argv.index('--')+1]; F=O+'/fin'; os.makedirs(F,exist_ok=True); LEG,Z0,Z1=1.115,.10,.90; D=(Z1-Z0)*(LEG-1)
f=lambda z:np.where(z<Z0,z,np.where(z>Z1,z+D,Z0+(z-Z0)*LEG))
UP=[i for i,b in enumerate(BONES) if b.split('_')[0] in('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky','tail','hair','head')]
for n in ('p_body.npz','p_body2.npz','p_cloth2.npz','p_hair.npz'):
    P=load(O+'/'+n)
    for k,m in P.items():
        z=m['co'][:,2].copy(); up=m['W'][:,UP].sum(1)>.3; m['co'][:,2]=np.where(up,z+D,f(z)); q=(~up)&(z>Z0)&(z<Z1)
        if 'nrm' in m: m['nrm']=np.array(m['nrm']); m['nrm'][q,2]/=LEG; m['nrm'][q]/=np.linalg.norm(m['nrm'][q],axis=1,keepdims=True)
    save(F+'/'+n,P)
J=json.load(open(O+'/J3.json'))
for k,v in J.items():
    v[2]=float(v[2]+D) if k.split('_')[0] in('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky','tail','hair','head') else float(f(np.array(v[2])))
J['_prop']=[LEG,Z0,D]; json.dump(J,open(F+'/J3.json','w')); shutil.copy(O+'/lids.npz',F+'/lids.npz'); print('腿长',round(J['thigh_l'][2],3),'抬高',round(D,4),'zmin')
