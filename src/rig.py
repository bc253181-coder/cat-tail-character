# 生成 rig.json：骨骼表 + 裙摆终点 + 大腿采样点 + 闭眼角度
import json,numpy as np,os,re,sys
D=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); B=D+'/build/fin/'; J=json.load(open(B+'J3.json'))
src=open(D+'/src/lib.py',encoding='utf8').read(); ns={'np':np}; a=src.index('BONES=['); b=src.index('def ss('); exec(src[a:b],ns); BONES,PAR=ns['BONES'],ns['PAR']
_l,_z,_d=J['_prop']; LZ=lambda z:_z+(z-_z)*_l
bi={n:i for i,n in enumerate(BONES)}
z=np.load(B+'p_body.npz'); c=np.load(B+'p_cloth2.npz'); S=[]
for co,W in ((z['skin|co'],z['skin|W']),(c['shorts|co'],c['shorts|W'])):
    for s in (1,-1):
        for h in np.arange(LZ(.700),LZ(.9)+.055,.0125):
            q=np.where((np.abs(co[:,2]-h)<.0065)&(co[:,0]*s>-.002)&(np.abs(co[:,0])<.2))[0]
            if len(q)<8: continue
            C=co[q].mean(0); p=co[q]-C
            for a in np.arange(0,2*np.pi,2*np.pi/16):
                k=q[np.argmax(p[:,0]*np.cos(a)+p[:,1]*np.sin(a))]; w=W[k]; o=np.argsort(-w)[:4]; o=o[w[o]>.01]; S.append(dict(p=np.round(co[k],5).tolist(),b=o.tolist(),w=np.round(w[o]/w[o].sum(),4).tolist()))
S=list({json.dumps(x):x for x in S}.values())
L=np.load(B+'lids.npz'); lc={}
for s in 'lr':
    x,u,d=[L[f'{s}_{k}'] for k in 'xud']; c0=L[f'c_{s}']; m=len(u)//2; ang=lambda v:np.arctan2(v[...,1],.0+np.abs(v[...,0])); print(s,'lid u',np.round(u[m],4),'d',np.round(d[m],4)); U=u[len(u)//4:3*len(u)//4]; Dn=d[len(u)//4:3*len(u)//4]
    r=float(L['r']); lc[s]=float(np.max(np.arcsin(np.clip(U[:,0]/r,-1,1))-np.arcsin(np.clip(Dn[:,0]/r,-1,1))))*1.02
rig=dict(names=BONES,parent=[bi[PAR[b]] if PAR[b] else -1 for b in BONES],J=[np.round(J[b],5).tolist() for b in BONES],skirtEnd=[np.round(J[f'skirtend_{i:02d}'],5).tolist() for i in range(16)],nTail=12,tailDrop=50,thighSamples=S,lidClose=lc)
json.dump(rig,open(D+'/build/rig.json','w')); print(len(BONES),'bones',len(S),'samples',lc)
